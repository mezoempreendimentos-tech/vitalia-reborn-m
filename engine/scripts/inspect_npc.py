import json
p = r"C:\Users\mezoe\Aethernus - Minimax\engine\data\world\01\01\01\00\npcs.json"
raw = open(p, "rb").read()
print("total bytes:", len(raw))
print("hex dump first 100:")
for i in range(0, min(100, len(raw)), 16):
    chunk = raw[i:i+16]
    hex_part = " ".join(f"{b:02x}" for b in chunk)
    ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
    print(f"  {i:04x}: {hex_part:<48} {ascii_part}")
