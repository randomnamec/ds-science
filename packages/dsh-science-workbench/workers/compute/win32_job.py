"""Native Windows primitives. No shell, administrator service or WSL required.

Targets start suspended, inside a capability-free AppContainer, and join a
kill-on-close Job Object before their first instruction. Only reviewed runtime
directories and the job's input/output directories receive that container SID.
"""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import hashlib
from contextlib import contextmanager
from functools import lru_cache

K = C.WinDLL('kernel32', use_last_error=True)
A = C.WinDLL('advapi32', use_last_error=True)
U = C.WinDLL('userenv', use_last_error=True)
P = C.c_void_p
SIZE = C.c_size_t


def bind(lib, name, args, result=W.BOOL):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = args, result
    return fn


close = bind(K, 'CloseHandle', [W.HANDLE])
local_free = bind(K, 'LocalFree', [P], P)
create_job = bind(K, 'CreateJobObjectW', [P, W.LPCWSTR], W.HANDLE)
open_job = bind(K, 'OpenJobObjectW', [W.DWORD, W.BOOL, W.LPCWSTR], W.HANDLE)
set_job = bind(K, 'SetInformationJobObject', [W.HANDLE, C.c_int, P, W.DWORD])
query_job = bind(K, 'QueryInformationJobObject', [W.HANDLE, C.c_int, P, W.DWORD, P])
assign_job = bind(K, 'AssignProcessToJobObject', [W.HANDLE, W.HANDLE])
terminate_job = bind(K, 'TerminateJobObject', [W.HANDLE, W.UINT])
wait = bind(K, 'WaitForSingleObject', [W.HANDLE, W.DWORD], W.DWORD)
exit_code = bind(K, 'GetExitCodeProcess', [W.HANDLE, C.POINTER(W.DWORD)])
resume = bind(K, 'ResumeThread', [W.HANDLE], W.DWORD)
terminate_process = bind(K, 'TerminateProcess', [W.HANDLE, W.UINT])
init_attrs = bind(K, 'InitializeProcThreadAttributeList', [P, W.DWORD, W.DWORD, C.POINTER(SIZE)])
update_attrs = bind(K, 'UpdateProcThreadAttribute', [P, W.DWORD, SIZE, P, SIZE, P, P])
delete_attrs = bind(K, 'DeleteProcThreadAttributeList', [P], None)
create_profile = bind(U, 'CreateAppContainerProfile', [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, P, W.DWORD, C.POINTER(P)], C.c_long)
derive_sid = bind(U, 'DeriveAppContainerSidFromAppContainerName', [W.LPCWSTR, C.POINTER(P)], C.c_long)
delete_profile = bind(U, 'DeleteAppContainerProfile', [W.LPCWSTR], C.c_long)
free_sid = bind(A, 'FreeSid', [P], P)
sid_text = bind(A, 'ConvertSidToStringSidW', [P, C.POINTER(W.LPWSTR)])
get_security = bind(A, 'GetNamedSecurityInfoW', [W.LPWSTR, W.DWORD, W.DWORD, C.POINTER(P), P, C.POINTER(P), P, C.POINTER(P)], W.DWORD)
security_text = bind(A, 'ConvertSecurityDescriptorToStringSecurityDescriptorW', [P, W.DWORD, W.DWORD, C.POINTER(W.LPWSTR), P])
set_file_security = bind(A, 'SetFileSecurityW', [W.LPCWSTR, W.DWORD, P])
init_descriptor = bind(A, 'InitializeSecurityDescriptor', [P, W.DWORD])
set_descriptor_acl = bind(A, 'SetSecurityDescriptorDacl', [P, W.BOOL, P, W.BOOL])
create_mutex = bind(K, 'CreateMutexW', [P,W.BOOL,W.LPCWSTR], W.HANDLE)
release_mutex = bind(K, 'ReleaseMutex', [W.HANDLE])


def check(ok):
    if not ok:
        raise C.WinError(C.get_last_error())
    return ok


class IO(C.Structure):
    _fields_ = [(k, C.c_ulonglong) for k in ('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]


class BasicLimits(C.Structure):
    _fields_ = [('process_time',C.c_longlong),('job_time',C.c_longlong),('flags',W.DWORD),
                ('min_working',SIZE),('max_working',SIZE),('active_limit',W.DWORD),
                ('affinity',SIZE),('priority',W.DWORD),('scheduling',W.DWORD)]


class ExtendedLimits(C.Structure):
    _fields_ = [('basic',BasicLimits),('io',IO),('process_memory',SIZE),('job_memory',SIZE),('peak_process',SIZE),('peak_job',SIZE)]


class Accounting(C.Structure):
    _fields_ = [(k,C.c_longlong) for k in ('user_time','kernel_time','period_user','period_kernel')] + [(k,W.DWORD) for k in ('faults','total','active','terminated')]


class CpuRate(C.Structure):
    _fields_ = [('flags',W.DWORD),('rate',W.DWORD)]


class SecurityCapabilities(C.Structure):
    _fields_ = [('sid',P),('capabilities',P),('count',W.DWORD),('reserved',W.DWORD)]


class StartupInfo(C.Structure):
    _fields_ = [('cb',W.DWORD),('reserved',W.LPWSTR),('desktop',W.LPWSTR),('title',W.LPWSTR)] + [(k,W.DWORD) for k in ('x','y','x_size','y_size','x_chars','y_chars','fill','flags')] + [('show',W.WORD),('reserved_size',W.WORD),('reserved_bytes',P),('stdin',W.HANDLE),('stdout',W.HANDLE),('stderr',W.HANDLE)]


class StartupInfoEx(C.Structure):
    _fields_ = [('info',StartupInfo),('attributes',P)]


class ProcessInfo(C.Structure):
    _fields_ = [('process',W.HANDLE),('thread',W.HANDLE),('pid',W.DWORD),('tid',W.DWORD)]


class Trustee(C.Structure):
    _fields_ = [('multiple',P),('operation',C.c_int),('form',C.c_int),('kind',C.c_int),('name',P)]


class ExplicitAccess(C.Structure):
    _fields_ = [('permissions',W.DWORD),('mode',C.c_int),('inheritance',W.DWORD),('trustee',Trustee)]


set_acl_entries = bind(A, 'SetEntriesInAclW', [W.ULONG,C.POINTER(ExplicitAccess),P,C.POINTER(P)], W.DWORD)


@contextmanager
def acl_lock(path):
    name = 'Local\\dsscience.acl.'+hashlib.sha256(str(path).casefold().encode()).hexdigest()
    mutex = create_mutex(None,False,name)
    check(mutex)
    acquired = False
    try:
        acquired = wait(mutex,10000) in (0,0x80)
        if not acquired: raise TimeoutError('WINDOWS_ACL_LOCK_TIMEOUT')
        yield
    finally:
        if acquired: release_mutex(mutex)
        close(mutex)


def directory_metadata(path, sid, remove=False):
    """Update this directory alone; SetFileSecurity never propagates to children."""
    descriptor, old_acl, new_acl = P(),P(),P()
    code = get_security(str(path),1,4,None,None,C.byref(old_acl),None,C.byref(descriptor))
    if code: raise C.WinError(code)
    try:
        if not old_acl: raise ValueError('WINDOWS_NULL_DIRECTORY_DACL')
        entry = ExplicitAccess(0x1200a9,4 if remove else 1,0,Trustee(None,0,0,0,sid))
        code = set_acl_entries(1,C.byref(entry),old_acl,C.byref(new_acl))
        if code: raise C.WinError(code)
        security = C.create_string_buffer(64)
        check(init_descriptor(security,1))
        check(set_descriptor_acl(security,True,new_acl,False))
        check(set_file_security(str(path),4,security))
    finally:
        if new_acl: local_free(new_acl)
        local_free(descriptor)


create_process = bind(K, 'CreateProcessW', [W.LPCWSTR,W.LPWSTR,P,P,W.BOOL,W.DWORD,P,W.LPCWSTR,P,C.POINTER(ProcessInfo)])


@lru_cache(maxsize=1)
def current_sid():
    result = subprocess.run(['whoami.exe','/user','/fo','csv','/nh'], capture_output=True, check=True)
    return re.search(rb'S-1-5-[0-9-]+', result.stdout).group().decode('ascii')


def private_directory(path):
    """Remove broad inherited grants from this application-owned control directory."""
    subprocess.run(['icacls.exe', str(path), '/inheritance:r', '/grant:r',
                    '*'+current_sid()+':(OI)(CI)F', '*S-1-5-18:(OI)(CI)F'], capture_output=True, check=True)
    assert_private(path)


def assert_private(path):
    descriptor, owner, acl = P(), P(), P()
    code = get_security(str(path), 1, 5, C.byref(owner), None, C.byref(acl), None, C.byref(descriptor))
    if code:
        raise C.WinError(code)
    text = W.LPWSTR()
    try:
        check(acl.value and security_text(descriptor, 1, 5, C.byref(text), None))
        sddl = text.value
        owner_text = W.LPWSTR()
        check(sid_text(owner, C.byref(owner_text)))
        try:
            if owner_text.value not in {current_sid(), 'S-1-5-18', 'S-1-5-32-544'}:
                raise ValueError('UNSAFE_WINDOWS_CONTROL_OWNER')
        finally:
            local_free(owner_text)
        # LA is the built-in Administrator; OW is OWNER RIGHTS, checked above.
        allowed = {current_sid(), 'SY', 'BA', 'LA', 'OW', 'S-1-5-18', 'S-1-5-32-544'}
        for ace in re.findall(r'\(([^()]+)\)', sddl):
            fields = ace.split(';')
            if fields[0] in ('A','OA') and fields[5] not in allowed:
                # Path normalization needs directory metadata on ancestors.
                # A noninheriting RX ACE on a directory grants no file reads.
                rights = fields[2]
                mask = int(rights,16) if rights.startswith('0x') else {'FRFX':0x1200a9}.get(rights,0xffffffff)
                metadata = (Path(path).is_dir() and not fields[1]
                            and re.fullmatch(r'S-1-15-2-[0-9-]+',fields[5])
                            and not mask & ~0x1200a9)
                if metadata: continue
                raise ValueError('UNSAFE_WINDOWS_CONTROL_ACL:'+fields[5])
    finally:
        if text:
            local_free(text)
        local_free(descriptor)


class Container:
    def __init__(self, name):
        self.name, self.sid, self.grants = name, P(), []
        self.permission_warnings, self.metadata_grants = [], set()
        code = create_profile(name, name, 'Science Workbench compute task', None, 0, C.byref(self.sid))
        if code != 0:
            # Crash recovery may find an existing profile with this job's name.
            if code & 0xffffffff != 0x800700b7:
                raise OSError('CreateAppContainerProfile: '+hex(code & 0xffffffff))
            if derive_sid(name, C.byref(self.sid)) != 0:
                raise OSError('DeriveAppContainerSidFromAppContainerName failed')
        value = W.LPWSTR()
        check(sid_text(self.sid, C.byref(value)))
        self.text = value.value
        local_free(value)

    def grant(self, path, rights, inherited=True):
        path = Path(path).resolve(strict=True)
        if not inherited:
            try:
                with acl_lock(path): directory_metadata(path,self.sid)
            except OSError as error:
                self.permission_warnings.append(str(path)+': '+str(error))
                return
            self.grants.append(path)
            self.metadata_grants.add(path)
            return
        access = '(OI)(CI)'+rights
        with acl_lock(path):
            result = subprocess.run(['icacls.exe', str(path), '/grant', '*'+self.text+':'+access], capture_output=True,timeout=30)
        if result.returncode:
            # Program Files may already permit AppContainer reads while denying
            # ACL edits to a regular user. The OS still checks every actual read.
            if rights == 'RX':
                self.permission_warnings.append(str(path)+': '+result.stderr.decode('utf-8',errors='replace'))
                return
            result.check_returncode()
        self.grants.append(path)
        self.metadata_grants.discard(path)
        if rights == 'M':
            subprocess.run(['icacls.exe', str(path), '/setintegritylevel', '(OI)(CI)L'], capture_output=True, check=True)

    def path_metadata(self, path):
        # GetFinalPathNameByHandle/GetLongPathName inspect parent directories.
        # These ACEs apply to each ancestor itself, never its other children.
        for parent in reversed(Path(path).resolve(strict=True).parents):
            if parent not in self.grants:
                self.grant(parent,'RX',inherited=False)

    def close(self):
        errors = []
        for path in reversed(self.grants):
            try:
                with acl_lock(path):
                    if path in self.metadata_grants:
                        directory_metadata(path,self.sid,remove=True)
                    else:
                        result = subprocess.run(['icacls.exe', str(path), '/remove:g', '*'+self.text], capture_output=True,timeout=30)
                        if result.returncode: errors.append('ACL:'+str(result.returncode))
            except Exception as error: errors.append('ACL:'+str(error))
        code = delete_profile(self.name)
        if code: errors.append('PROFILE:'+hex(code & 0xffffffff))
        free_sid(self.sid)
        if errors: raise OSError('WINDOWS_CONTAINER_CLEANUP_FAILED:'+','.join(errors))


class Job:
    def __init__(self, name, cpus, memory_mb):
        self.handle = create_job(None, name)
        check(self.handle)
        # An existing named job is never adopted as a new task owner.
        if C.get_last_error() == 183:
            close(self.handle)
            raise ValueError('WINDOWS_JOB_ALREADY_EXISTS')
        try:
            limits = ExtendedLimits()
            limits.basic.flags = 0x2000 | 0x200 | 0x8 | 0x10  # kill-on-close, job memory, active processes, affinity
            limits.basic.active_limit = 128
            cores = min(os.cpu_count() or 1, C.sizeof(SIZE)*8)
            if not 1 <= cpus <= cores:
                raise ValueError('INSUFFICIENT_CPU_CORES')
            limits.basic.affinity = (1 << cpus)-1
            limits.job_memory = memory_mb * 1048576
            check(set_job(self.handle, 9, C.byref(limits), C.sizeof(limits)))
            rate = CpuRate(1 | 4, max(1, min(10000, int(10000*cpus/cores))))
            check(set_job(self.handle, 15, C.byref(rate), C.sizeof(rate)))
        except BaseException:
            close(self.handle)
            raise

    def active(self):
        info = Accounting()
        check(query_job(self.handle, 1, C.byref(info), C.sizeof(info), None))
        return info.active

    def stop(self):
        check(terminate_job(self.handle, 1))
        deadline = time.monotonic()+10
        while self.active() and time.monotonic() < deadline:
            time.sleep(.03)
        if self.active():
            raise ValueError('WINDOWS_JOB_TERMINATION_NOT_CONFIRMED')

    def close(self):
        close(self.handle)


def spawn(argv, cwd, env, job, container, stdout, stderr):
    import msvcrt
    size = SIZE()
    init_attrs(None, 2, 0, C.byref(size))
    attributes = C.create_string_buffer(size.value)
    check(init_attrs(attributes, 2, 0, C.byref(size)))
    info = StartupInfoEx()
    info.info.cb = C.sizeof(info)
    info.info.flags = 0x100
    info.attributes = C.cast(attributes, P)
    security = SecurityCapabilities(container.sid, None, 0, 0)
    target = ProcessInfo()
    with open(os.devnull, 'rb') as stdin:
        handles = (W.HANDLE*3)(*[msvcrt.get_osfhandle(f.fileno()) for f in (stdin, stdout, stderr)])
        info.info.stdin, info.info.stdout, info.info.stderr = handles
        for handle in handles:
            os.set_handle_inheritable(handle, True)
        try:
            check(update_attrs(attributes, 0, 0x20009, C.byref(security), C.sizeof(security), None, None))
            check(update_attrs(attributes, 0, 0x20002, handles, C.sizeof(handles), None, None))
            block = C.create_unicode_buffer('\0'.join(k+'='+v for k,v in sorted(env.items(), key=lambda i:i[0].upper()))+'\0\0')
            check(create_process(argv[0], C.create_unicode_buffer(subprocess.list2cmdline(argv)), None, None, True,
                                 0x80000 | 0x400 | 0x4 | 0x08000000, block, str(cwd), C.byref(info), C.byref(target)))
            try:
                check(assign_job(job.handle, target.process))
                if resume(target.thread) == 0xffffffff:
                    raise C.WinError(C.get_last_error())
            except BaseException as error:
                try:
                    check(terminate_process(target.process, 1))
                    check(wait(target.process, 10000) == 0)
                except BaseException:
                    error.termination_confirmed = False
                finally:
                    close(target.process)
                raise
            return target.process
        finally:
            if target.thread:
                close(target.thread)
            delete_attrs(attributes)
            for handle in handles:
                os.set_handle_inheritable(handle, False)


def process_result(handle):
    if wait(handle, 0) == 258:
        return None
    result = W.DWORD()
    check(exit_code(handle, C.byref(result)))
    return result.value
