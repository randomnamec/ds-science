"""Only the approved DeepSeek authentication component resolves this reference.

No key is returned to a tool, browser, model, log or shell argument. The caller
transfers it once through an anonymous pipe to the dedicated transport process.
"""
import getpass, os, sys, termios, warnings

CREDENTIAL_REF = 'env:DSH_SCIENCE_DEEPSEEK_API_KEY'
_NAME = CREDENTIAL_REF[4:]

def ready():
    return bool(os.environ.get(_NAME))

def resolve(interactive=False):
    value = os.environ.pop(_NAME, None)
    if value:
        if '\n' in value or '\r' in value:
            raise RuntimeError('CREDENTIAL_FORMAT_INVALID')
        return value
    if not interactive:
        raise RuntimeError('CREDENTIAL_NOT_CONFIGURED')
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise RuntimeError('CREDENTIAL_REQUIRES_LOCAL_TTY')
    # Require a controlling terminal. Never accept getpass's echoed fallback.
    fd = os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY)
    before = termios.tcgetattr(fd)
    try:
        masked = before.copy()
        masked[3] &= ~termios.ECHO
        termios.tcsetattr(fd, termios.TCSAFLUSH, masked)
        if termios.tcgetattr(fd)[3] & termios.ECHO:
            raise RuntimeError('CREDENTIAL_ECHO_DISABLE_FAILED')
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            value = getpass.getpass('DeepSeek test key (hidden, memory only): ')
        if not value or '\n' in value or '\r' in value:
            raise RuntimeError('CREDENTIAL_EMPTY_OR_INVALID')
        return value
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, before)
        os.close(fd)

if __name__ == '__main__':
    if sys.argv[1:] == ['--status']:
        print('CREDENTIAL_READY: ' + ('YES' if ready() else 'NO'))
    else:
        raise SystemExit('Only --status is exposed; use the reviewed local launcher.')
