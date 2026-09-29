import threading,time
threading.Thread(target=lambda:(time.sleep(.4),print("LATE_SYNTHETIC_OUTPUT")),daemon=True).start()
