import os
try: open(parameters["probe_path"]).read();print("READ_UNEXPECTED")
except OSError: print("READ_DENIED")
