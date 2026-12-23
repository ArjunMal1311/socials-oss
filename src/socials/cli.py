"""The `socials` command: socials <group> [profile] <command> [args...]. Each command is a module's main()."""
import runpy
import sys

COMMANDS = {
    "ai": {
        "check": "socials.ai.cli.ai_check",
    },
    "agent": {
        "run": "socials.ai.cli.agent",
        "pipeline": "socials.ai.cli.agent",
        "next": "socials.ai.cli.agent",
        "submit": "socials.ai.cli.agent",
        "status": "socials.ai.cli.agent",
    },
    "db": {
        "init": "socials.db.init_db",
    },
    "profile": {
        "apply": "socials.pipeline.context.profile_file",
        "check": "socials.pipeline.context.profile_file",
        "export": "socials.pipeline.context.profile_file",
    },
    "instagram": {
        "ideas": "socials.pipeline.ideas.idea_generator",
        "review": "socials.pipeline.ideas.review",
        "script": "socials.pipeline.script.script_generator",
        "analyze": "socials.pipeline.analyze.cli",
        "winners": "socials.pipeline.ideas.own_winners",
        "publish": "socials.reels.publish.publish_reels",
    },
    "utils": {
        "learning": "socials.pipeline.learn.learning",
        "profiling": "socials.pipeline.refresh.profiling",
        "tracking": "socials.reels.tracking.tracking",
        "refresh": "socials.pipeline.refresh.apify_fetch",
        "targets": "socials.pipeline.targets.manage",
        "voices": "socials.pipeline.research.topic_voices",
        "hooks": "socials.pipeline.research.hook_study",
    },
}
NEEDS_PROFILE = {"instagram", "utils"}
PASS_COMMAND = {"profile", "agent"}   # the module reads the subcommand itself
DEMO_MODULE = "socials.demo"
COSTS_MODULE = "socials.utils.costs"

USAGE = """usage:
  socials demo                                   run the whole loop on sample data (no keys needed)
  socials costs [--days N]                       what runs spent: Apify $, model tokens and $
  socials agent pipeline <profile>               run refresh, learning, ideas with your coding agent as the model
  socials agent run <command...> | next | submit <id> <file> | status
  socials ai check                               check the configured model can do every step
  socials db init                                create the database tables
  socials profile check <file.yaml>              what is missing or vague in a profile before it is used
  socials profile apply <file.yaml>              load a profile (niche, settings, accounts to learn from)
  socials profile export <slug> [--out file]
  socials utils     <profile> refresh | learning | targets | tracking | profiling | voices | hooks [args...]
  socials instagram <profile> ideas | review | script | analyze | winners | publish [args...]
"""


def resolve(argv):
    """(module, args) for a command line, or None when it is not a known command."""
    if len(argv) < 2:
        return None
    if argv[1] == "demo":
        return DEMO_MODULE, argv[2:]
    if argv[1] == "costs":
        return COSTS_MODULE, argv[2:]
    if argv[1] not in COMMANDS:
        return None
    group = argv[1]
    index = 3 if group in NEEDS_PROFILE else 2
    if len(argv) <= index or argv[index] not in COMMANDS[group]:
        return None
    profile_args = argv[2:index] if group in NEEDS_PROFILE else []
    rest = argv[index:] if group in PASS_COMMAND else argv[index + 1:]
    return COMMANDS[group][argv[index]], profile_args + rest


def main() -> None:
    resolved = resolve(sys.argv)
    if resolved is None:
        print(USAGE)
        sys.exit(0 if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help") else 1)
    module, args = resolved
    sys.argv = [module] + args
    if module != COSTS_MODULE:
        import atexit
        from socials.utils.costs import print_session_summary
        atexit.register(print_session_summary)
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
