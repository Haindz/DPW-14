import sys
print("=== PYTHON SYS.PATH ===")
for p in sys.path:
    print(" ", p)

try:
    from delta.tables import DeltaTable
    print("DELTA_TABLE_IMPORT_SUCCESSFUL")
except Exception as e:
    print("DELTA_IMPORT_ERROR:", type(e).__name__, e)
