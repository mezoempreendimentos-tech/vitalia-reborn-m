import json
# Testa o que o parser vê
text = '\n  "npcs": {},\n  "_meta": {}\n}'
try:
    j = json.loads(text)
    print("OK:", j)
except json.JSONDecodeError as e:
    print("error msg:", e.msg)
    print("pos:", e.pos, "col:", e.colno, "line:", e.lineno)
    print("char at pos:", repr(text[e.pos]) if e.pos < len(text) else "EOF")
    print("ctx:", repr(text[max(0,e.pos-10):e.pos+10]))
