"""Command-line entrypoint that runs or resumes a SocialPilot AI session with terminal-based human review."""

import argparse
import uuid

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from socialpilot.config import DB_URI
from socialpilot.graph import build_graph


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("goal", nargs="?", help="High-level goal")
    ap.add_argument("--thread-id", help="Resume an existing run")
    args = ap.parse_args()

    thread_id = args.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    print(f"[thread_id = {thread_id}]")

    with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
        checkpointer.setup()
        graph = build_graph(checkpointer)

        if args.thread_id:
            result = graph.invoke(None, config)
        elif args.goal:
            result = graph.invoke({"goal": args.goal}, config)
        else:
            ap.error("provide a goal or --thread-id")

        while "__interrupt__" in result:
            payload = result["__interrupt__"][0].value
            print(f"\n===== DRAFT (revision {payload['revisions']}) =====\n")
            print(payload["draft"])
            ans = input("\nApprove? [y/N]: ").strip().lower()
            if ans == "y":
                resume = {"approved": True}
            else:
                resume = {"approved": False, "feedback": input("Feedback: ")}
            result = graph.invoke(Command(resume=resume), config)

        print("\n===== FINAL OUTPUT =====\n")
        print(result.get("draft", ""))


if __name__ == "__main__":
    main()
