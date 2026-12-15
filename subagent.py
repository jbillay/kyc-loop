from session import Session

def build_sub_session(parent: Session, system_prompt: str, agent: str) -> Session:
    if not parent.confirmed_lei:
        raise ValueError("The confirmed LEI is missing")
    message = {"role": "system", "content": system_prompt}
    agent_session = Session(
        run_id=parent.run_id,
        confirmed_lei=parent.confirmed_lei,
        messages=[message],
        trace_path=parent.trace_path,
        agent=agent
    )
    return agent_session
