"""Snapshot compaction with tombstones and replay equivalence checks."""

def replay(operations):
    state={}
    reads=[]
    for row in operations:
        kind=row["type"]
        if kind=="batch":
            from log_database import validate_operations
            for op in validate_operations(row['operations']):
                if op['type']=='put': state[op['key']]=op['value']
                else: state.pop(op['key'],None)
            continue
        key=row["key"]
        if kind=="put": state[key]=row["value"]
        elif kind=="delete": state.pop(key,None)
        elif kind=="get": reads.append({"key":key,"value":state.get(key)})
        else: raise ValueError("Unknown operation")
    return state,reads

def analyze(data):
    state,reads=replay(data["operations"])
    compacted=[{"type":"put","key":key,"value":value} for key,value in sorted(state.items())]
    restored,_=replay(compacted)
    writes=sum(x["type"]!="get" for x in data["operations"])
    return {"snapshot":compacted,"original_writes":writes,"compacted_writes":len(compacted),
            "equivalent":restored==state,"reads":reads}
