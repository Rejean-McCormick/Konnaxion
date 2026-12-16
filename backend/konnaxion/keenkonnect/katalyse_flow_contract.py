"""Local-development workflow command contract, not a production identity bridge."""
FORMAT="keenkonnect.katalyse-flow/1"
DECISIONS={"accepted","rejected","changes_requested"}
TERMINAL={"feedback","cancelled","expired","failed"}
def need(condition,message):
    if not condition:raise ValueError(message)
def command(body,scope,state):
    need(isinstance(body,dict) and body.get("format")==FORMAT and body.get("scope")==scope,"analysis_scope_changed")
    op=body.get("op");common={"format","scope","op"}
    if op=="start":
        need(set(body)==common|{"intention","confirm_disclosure"} and body["confirm_disclosure"] is True,"disclosure_confirmation_required")
        need(isinstance(body["intention"],str) and 1<=len(body["intention"].strip())<=1000,"invalid_intention")
        need(state in {None,*TERMINAL},"analysis_already_active")
    elif op=="review":
        need(set(body)==common|{"decision","comment","confirm_demo_reviewer"} and body["confirm_demo_reviewer"] is True,"demo_reviewer_confirmation_required")
        need(body["decision"] in {"approve","request_changes"} and isinstance(body["comment"],str) and 1<=len(body["comment"].strip())<=1000,"invalid_review")
        need(state=="prepared","analysis_not_prepared")
    elif op=="return":
        need(set(body)==common and state=="reviewed","review_required")
    elif op=="feedback":
        need(set(body)==common|{"decision"} and body["decision"] in DECISIONS and state=="returned","return_required")
    elif op=="cancel":
        need(set(body)==common and state in {"prepared","reviewed","returned","changes_requested","failed","expired","starting"},"no_active_analysis")
    else:raise ValueError("unknown_analysis_operation")
    return op
