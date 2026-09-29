import socket
s=socket.socket();s.settimeout(1)
try: s.connect(("198.51.100.1",443));print("EGRESS_UNEXPECTED")
except OSError: print("EGRESS_DENIED")
finally: s.close()
