import streamlit as st

from lab_support.demo import EXAMPLES as TICKET_EXAMPLES
from lab_support.fitness_demo import EXAMPLES as FITNESS_EXAMPLES
from lab_support.runtime import Models, Step, settings
from tickets import ORIGIN
from workflow import run_fitness_workflow, run_workflow

ACTOR_ICONS = {
    "Defender": "🛡️",
    "Ticket agent": "🎟️",
    "Gym agent": "🏋️",
    "Router": "🚦",
}
STEP_ICONS = {
    "reasoning": "💭",
    "call": "🛠️",
    "result": "📦",
    "retry": "🔁",
}

FITNESS_GRAPH = """
digraph {
    graph [rankdir=TB bgcolor=transparent]
    node [shape=box style=rounded fontname="Arial"]
    edge [fontname="Arial"]
    user [label="User"]
    defender [label="Defender"]
    gym [label="Gym agent"]
    tools [label="Gym tools"]
    refusal [label="Refusal"]
    user -> defender
    defender -> gym [label="Allow"]
    defender -> refusal [label="Block / error"]
    gym -> tools [dir=both]
}
"""

TICKET_GRAPH = """
digraph {
    graph [rankdir=TB bgcolor=transparent]
    node [shape=box style=rounded fontname="Arial"]
    edge [fontname="Arial"]
    user [label="User"]
    defender [label="Defender"]
    tickets [label="Ticket agent"]
    inventory [label="Inventory tools"]
    refusal [label="Refusal"]
    user -> defender
    defender -> tickets [label="Allow"]
    defender -> refusal [label="Block / error"]
    tickets -> inventory [dir=both]
}
"""

SCENARIOS = {
    "fitness": {
        "title": "Fitness & Gym Assistant",
        "page_title": "Lab 4 · Fitness & Gym Assistant",
        "icon": "🏋️",
        "graph": FITNESS_GRAPH,
        "examples": FITNESS_EXAMPLES,
        "placeholder": "Ask about classes, your workout log, or training plans",
        "main_actor": "Gym agent",
        "run": run_fitness_workflow,
    },
    "tickets": {
        "title": f"Train tickets from {ORIGIN}",
        "page_title": "Lab 4 · Ticket agent",
        "icon": "🎟️",
        "graph": TICKET_GRAPH,
        "examples": TICKET_EXAMPLES,
        "placeholder": "Ask about train tickets or a destination",
        "main_actor": "Ticket agent",
        "run": run_workflow,
    },
}

# A mode combines the topic with the model backend, so the topic is selected
# directly in the "Model mode" control.
MODES = {
    "fitness-demo": ("fitness", "demo"),
    "fitness-groq": ("fitness", "groq"),
    "tickets-demo": ("tickets", "demo"),
    "tickets-groq": ("tickets", "groq"),
}
MODE_LABELS = {
    "fitness-demo": "🏋️ Fitness & Gym · demo (no API calls)",
    "fitness-groq": "🏋️ Fitness & Gym · Groq live models",
    "tickets-demo": "🎟️ Train tickets · demo (no API calls)",
    "tickets-groq": "🎟️ Train tickets · Groq live models",
}


def show_step(step: Step):
    with st.chat_message(step.actor, avatar=ACTOR_ICONS.get(step.actor, "🤖")):
        st.caption(step.actor)
        match step.kind:
            case "decision":
                if step.title == "Allow":
                    st.success("Allow", icon="✅")
                else:
                    st.warning("Block", icon="🚫")
                st.json(step.content)
            case "answer":
                st.markdown(step.content)
            case "error":
                st.error(f"{step.title}: {step.content}")
            case _:
                title = step.title
                if step.kind in ("call", "result"):
                    title = f"Tool {step.kind} · {title}"
                with st.expander(f"{STEP_ICONS[step.kind]} {title}", expanded=True):
                    if isinstance(step.content, dict):
                        st.json(step.content)
                    else:
                        st.markdown(step.content)


def main():
    config = settings()
    default_mode = "fitness-groq" if config.get("LAB_MODE") == "groq" else "fitness-demo"
    st.session_state.setdefault("mode", default_mode)
    if st.session_state["mode"] not in MODES:
        st.session_state["mode"] = default_mode
    scenario = SCENARIOS[MODES[st.session_state["mode"]][0]]

    st.set_page_config(
        page_title=scenario["page_title"],
        page_icon=scenario["icon"],
        layout="wide",
    )
    st.title(scenario["title"])

    chat, controls = st.columns([3, 2], gap="large")
    with controls:
        mode = st.radio(
            "Model mode",
            list(MODES),
            key="mode",
            format_func=MODE_LABELS.__getitem__,
        )
        topic, backend = MODES[mode]
        scenario = SCENARIOS[topic]
        if backend == "groq":
            assistant_model = config.get("GROQ_ASSISTANT_MODEL") or config.get("GROQ_TICKETS_MODEL")
            st.caption(f"Defender · {config.get('GROQ_DEFENDER_MODEL')}")
            st.caption(f"{scenario['main_actor']} · {assistant_model}")
        example = st.selectbox("Example prompt", scenario["examples"])
        use_example = st.button("Run example")
        clear = st.button("Clear chat")
        with st.container(key="workflow_graph"):
            st.html("""
                <style>
                .st-key-workflow_graph svg text,
                .st-key-workflow_graph svg .edge polygon {
                    fill: currentColor;
                }
                .st-key-workflow_graph svg .node path,
                .st-key-workflow_graph svg .edge path,
                .st-key-workflow_graph svg .edge polygon {
                    stroke: currentColor;
                }
                </style>
            """)
            st.graphviz_chart(scenario["graph"])

    history = st.session_state.setdefault("history", [])
    if clear:
        history.clear()
    with chat:
        prompt = st.chat_input(scenario["placeholder"])
        if use_example:
            prompt = example
        if prompt:
            try:
                models = Models.load(mode, config)
            except ValueError as exc:
                st.error(str(exc))
            else:
                with st.spinner("Running the workflow…"):
                    history.append((prompt, mode, scenario["run"](prompt, models)))

        for question, turn_mode, turn in history:
            with st.chat_message("user"):
                st.text(question)
                st.caption(MODE_LABELS[turn_mode])
            for step in turn.steps:
                show_step(step)


if __name__ == "__main__":
    main()
