"""Read-only legacy projection. A v1 candidate/fixture never becomes a v2 executor receipt."""
import copy
from store import ScienceError

def receipt_view(record):
 if record.get('schema_version')=='2.0':return {'source_schema':'2.0','record':copy.deepcopy(record),'migrated':False}
 if record.get('schema_version')=='1.0' and record.get('entity_type')=='AnalysisRun':
  return {'source_schema':'1.0','record':copy.deepcopy(record),'migrated':False,'execution_backend':'LEGACY_UNSPECIFIED','legacy_exit_code':record.get('exit_code'),'request_completion':'UNKNOWN','v2_executor_success_verified':False,'limitation':'Original candidate/fixture semantics retained; no fabricated kernel request, migration or reproduction.'}
 raise ScienceError('SCIENCE_SCHEMA_UNSUPPORTED')
