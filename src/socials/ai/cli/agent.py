"""socials agent: run the pipeline with the coding agent you are already using as the model (no API key).

    socials agent pipeline <profile>        refresh -> learning -> ideas, in the background
    socials agent run <command...>          any other command, e.g. `socials agent run instagram my-niche script --idea-id 12`
    socials agent next [--wait SECONDS]     print the next task (prompt + picture paths); exit 2 = none yet, 3 = run done
    socials agent submit <id> <file|->      hand in the answer for a task (a file, or - for stdin)
    socials agent status                    what the run is doing, and the end of its log

The agent loops `next` -> read the prompt and look at the pictures -> write the answer -> `submit`, until `next`
says DONE. See .claude/skills/agent-mode/SKILL.md (Claude Code) or AGENTS.md (Codex and others).
"""
import json
import os
import subprocess
import sys
import time

from socials.ai import agent_tasks

EXIT_WAITING, EXIT_DONE = 2, 3
_SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

FRAMES_HINT = ("The pictures are frames of one reel, in order, at the times shown before each. Look at every one "
               "and read the transcript before answering.")


def run_file() -> str:
    return os.path.join(agent_tasks.root(), "run.json")


def read_run() -> dict:
    try:
        with open(run_file(), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def write_run(state: dict) -> None:
    os.makedirs(agent_tasks.root(), exist_ok=True)
    tmp = run_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, run_file())


def alive(state: dict) -> bool:
    pid = state.get("pid")
    if not pid or state.get("finished"):
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError):
        return False


def log_tail(state: dict, lines: int = 25) -> str:
    try:
        with open(state.get("log") or "", encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return ""


def describe(commands: list) -> str:
    return " | ".join("socials " + " ".join(c) for c in commands)


def start(commands: list) -> int:
    state = read_run()
    if alive(state):
        print(f"A run is already going ({describe(state['commands'])}). Answer its tasks with `socials agent next`.")
        return 1
    os.makedirs(os.path.join(agent_tasks.root(), "runs"), exist_ok=True)
    log = os.path.join(agent_tasks.root(), "runs", time.strftime("%Y%m%d-%H%M%S") + ".log")
    write_run({"commands": commands, "log": log, "started": time.time(), "finished": False, "exit_codes": []})
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [_SRC, os.getenv("PYTHONPATH")])))
    with open(log, "a", encoding="utf-8") as out:
        proc = subprocess.Popen([sys.executable, "-m", "socials.ai.cli.agent", "_child"], env=env,
                                stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                start_new_session=True)
    state = read_run()
    state["pid"] = proc.pid
    write_run(state)
    print(f"Started: {describe(commands)}\nLog: {log}\n"
          "Now answer its tasks: run `socials agent next` until it prints DONE.")
    return 0


def child() -> int:
    """The background run: each command in turn, with every model call going to the agent."""
    state = read_run()
    env = dict(os.environ, SOCIALS_AGENT="1", PYTHONUNBUFFERED="1")
    for command in state.get("commands", []):
        print(f"\n$ socials {' '.join(command)}", flush=True)
        code = subprocess.call([sys.executable, "-c", "from socials.cli import main; main()", *command], env=env)
        state = read_run()
        state["exit_codes"] = state.get("exit_codes", []) + [code]
        write_run(state)
        if code != 0:
            print(f"(stopped: that command exited with {code})", flush=True)
            break
    state = read_run()
    state["finished"] = True
    write_run(state)
    return 0


def show(task_id: str) -> None:
    task = agent_tasks.read_task(task_id)
    pictures = task["image_paths"]
    print(f"TASK {task_id}   stage: {task.get('stage', 'default')}   pictures: {len(pictures)}   "
          f"answer: {'JSON only' if task.get('expect_json') else 'text'}")
    if len(pictures) > 1:
        print(FRAMES_HINT)
    print("----- prompt -----")
    print(task["prompt"])
    print("----- end of prompt -----")
    print(f"Write only the answer to a file, then: socials agent submit {task_id} <file>")


def cmd_next(args: list) -> int:
    wait = float(args[args.index("--wait") + 1]) if "--wait" in args else 90.0
    deadline = time.time() + wait
    while True:
        task_id = agent_tasks.next_task()
        if task_id:
            show(task_id)
            return 0
        state = read_run()
        if not alive(state):
            codes = state.get("exit_codes", [])
            ok = bool(state) and len(codes) == len(state.get("commands", [])) and all(c == 0 for c in codes)
            print(("DONE" if ok else "DONE (with errors)") + " - no more tasks.")
            tail = log_tail(state)
            if tail:
                print("----- end of the run log -----\n" + tail)
            return EXIT_DONE
        if time.time() >= deadline:
            print("WAITING - the run is busy (fetching, downloading or saving). Run `socials agent next` again.")
            return EXIT_WAITING
        time.sleep(1.0)


def cmd_submit(args: list) -> int:
    if len(args) != 2:
        print("usage: socials agent submit <task-id> <answer-file | ->")
        return 1
    task_id, source = args
    try:
        answer = sys.stdin.read() if source == "-" else open(source, encoding="utf-8").read()
        agent_tasks.submit(task_id, answer)
    except (OSError, ValueError) as e:
        print(f"Not submitted: {e}")
        return 1
    print(f"Submitted {task_id}. Next: socials agent next")
    return 0


def cmd_status() -> int:
    state = read_run()
    if not state:
        print("No run yet. Start one: socials agent pipeline <profile>")
        return 0
    print(f"{'running' if alive(state) else 'finished'}: {describe(state.get('commands', []))}")
    print(f"tasks waiting for an answer: {len(agent_tasks.pending())}")
    tail = log_tail(state, 15)
    if tail:
        print("----- end of the run log -----\n" + tail)
    return 0


def main(argv: list) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    action, rest = argv[0], argv[1:]
    if action == "_child":
        return child()
    if action == "pipeline":
        if len(rest) != 1:
            print("usage: socials agent pipeline <profile>")
            return 1
        p = rest[0]
        return start([["utils", p, "refresh"], ["utils", p, "learning"], ["instagram", p, "ideas"]])
    if action == "run":
        if not rest:
            print("usage: socials agent run <command...>   e.g. socials agent run instagram my-niche script")
            return 1
        return start([rest])
    if action == "next":
        return cmd_next(rest)
    if action == "submit":
        return cmd_submit(rest)
    if action == "status":
        return cmd_status()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
