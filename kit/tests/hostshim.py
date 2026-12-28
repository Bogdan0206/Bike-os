import time,gc
time.ticks_ms=lambda:0
time.ticks_diff=lambda a,b:a-b
time.ticks_add=lambda a,b:a+b
time.sleep_ms=lambda x:None
gc.mem_free=lambda:512000
