#!/usr/bin/env python3
"""Compile validated inputs into an immutable Fabro run config and native graph."""
import argparse
import base64
import json
import sys
from uuid import uuid4

from common import FACTORY, Rejected, canonical, ordered_tasks, project_config, read, task_of, validate, validate_payload

MILESTONE_MARKER = "    // APPROVED_TASK_GRAPH\n    init -> integrated [condition=\"outcome=succeeded\"]"
WORKER = "uv run --project .fabro --locked python .fabro/scripts/factory.py"


def compile_milestone(source, payload, project):
    if source.count(MILESTONE_MARKER) != 1:
        raise Rejected("Milestone graph is missing its task insertion point")
    nodes = []
    previous = "init"
    edges = []
    for index, item in enumerate(ordered_tasks(payload, project), 1):
        task = task_of(item)
        name = task["id"]
        workflow = task["workflow"]
        select, run, collect = f"select_{index}", f"task_{index}", f"collect_{index}"
        nodes.extend([
            f'    {select} [label="Activate {name}", shape=parallelogram, script="{WORKER} activate {name}", timeout="60s", max_visits=2]',
            f'    {run} [import="../workflows/{workflow}.fabro"]',
            f'    {collect} [label="Collect {name}", shape=parallelogram, script="{WORKER} collect {name}", timeout="60s", max_visits=2]',
        ])
        edges.extend([
            f'    {previous} -> {select} [condition="outcome=succeeded"]',
            f'    {select} -> {run} [condition="outcome=succeeded"]',
            f"    {select} -> rejected",
            f"    {run} -> {collect}",
            f"    {collect} -> rejected",
        ])
        previous = collect
    edges.append(f'    {previous} -> integrated [condition="outcome=succeeded"]')
    return source.replace(MILESTONE_MARKER, "\n".join([*nodes, *edges]))


def encode(payload):
    return base64.b64encode(canonical(payload)).decode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract")
    parser.add_argument("--project", default="gutterlight")
    parser.add_argument("--environment", default="local")
    parser.add_argument("--linear-mcp", action="store_true",
                        help="Connect Fabro to the existing Linear MCP using LINEAR_MCP_TOKEN")
    parser.add_argument("--design-context", help="JSON evidence exported from the existing design MCP")
    parser.add_argument("--previous-outcome", action="append", default=[], help="Prior Fabro evaluation JSON for product planning")
    args = parser.parse_args()
    payload = read(args.contract)
    task = task_of(payload)
    workflow = task["workflow"]
    project = project_config(args.project)
    validate_payload(workflow, payload, project)
    if task["dependencies"]:
        raise Rejected("Run tasks with prerequisites through a milestone")
    graph = f"../workflows/{workflow}.fabro"
    output = FACTORY / ".generated"
    output.mkdir(exist_ok=True)
    token = f"{task['id']}-{uuid4().hex[:10]}"
    if workflow == "milestone":
        source = (FACTORY / "workflows" / "milestone.fabro").read_text()
        graph = token + ".fabro"
        (output / graph).write_text(compile_milestone(source, payload, project))
    environment = {"FACTORY_PAYLOAD": encode(payload), "FACTORY_PROJECT": args.project}
    if args.design_context:
        context = read(args.design_context)
        if len(canonical(context)) > 60_000:
            raise Rejected("Design context snapshot exceeds 60 KB")
        environment["FACTORY_DESIGN_CONTEXT"] = encode(context)
    if args.previous_outcome:
        if workflow != "product":
            raise Rejected("Previous outcomes are input to product planning")
        previous = [validate("evaluation", read(file)) for file in args.previous_outcome]
        if len(canonical(previous)) > 60_000:
            raise Rejected("Previous outcomes exceed 60 KB")
        environment["FACTORY_PREVIOUS_OUTCOMES"] = encode(previous)
    path = output / (token + ".toml")
    with path.open("x") as config:
        config.write(f'_version = 1\n\n[workflow]\ngraph = {json.dumps(graph)}\n\n'
                     f'[run.environment]\nid = {json.dumps(args.environment)}\n\n'
                     '[run.environment.env]\n')
        for name, value in environment.items():
            config.write(f"{name} = {json.dumps(value)}\n")
        if args.linear_mcp:
            config.write('\n[run.agent.mcps.linear]\ntype = "http"\n'
                         'url = "https://mcp.linear.app/mcp"\n'
                         '[run.agent.mcps.linear.headers]\n'
                         'Authorization = "Bearer {{ secrets.LINEAR_MCP_TOKEN }}"\n')
    print(path)


if __name__ == "__main__":
    try:
        main()
    except (Rejected, OSError, KeyError, TypeError) as error:
        print(f"Invalid run input: {error}", file=sys.stderr)
        sys.exit(1)
