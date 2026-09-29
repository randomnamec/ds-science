# Deliberate self termination: real process-crash test, never an OOM simulation.
tools::pskill(Sys.getpid(),signal=9L)
Sys.sleep(2)
