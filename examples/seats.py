"""Fixed local ticket fixture. With no arguments this is the pinned check."""
import ast
from contextlib import closing
import hashlib
import json
import operator
import os
from pathlib import Path
import re
import sys
import time

ROLES = {"sales": "doors", "doors": "sales"}
HEADERS = {"sales": "def issue(row, seat):", "doors": "def locate(ticket):"}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}


def _integer(node, variables):
    """Interpret only bounded integer arithmetic. Never import or eval an answer."""
    if isinstance(node, ast.Name) and node.id in variables:
        return variables[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 100_000:
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = _integer(node.left, variables), _integer(node.right, variables)
        try:
            result = OPS[type(node.op)](a, b)
        except ZeroDivisionError:
            raise ValueError("Division by zero") from None
        if abs(result) <= 100_000_000:
            return result
    raise ValueError("Use only the supplied variables and small integer arithmetic")


def program(role, answer, width, first):
    """Check each direction against a third, enumerated seating chart."""
    number("sales", width)
    number("doors", first)
    if not re.fullmatch(r"[a-z0-9 (),+*/%_-]{1,180}", answer):
        raise ValueError("Return one short arithmetic expression on one line")
    try:
        node = ast.parse(answer, mode="eval").body
    except SyntaxError:
        raise ValueError("Invalid Python expression") from None
    if role == "doors" and (not isinstance(node, ast.Tuple) or len(node.elts) != 2):
        raise ValueError("Return a pair of integers (row, seat)")
    ticket = first
    for row in range(1, 13):
        for seat in range(1, width + 1):
            if role == "sales":
                inputs, expected = {"row": row, "seat": seat}, ticket
                actual = _integer(node, inputs)
            else:
                inputs, expected = {"ticket": ticket}, (row, seat)
                actual = tuple(_integer(item, inputs) for item in node.elts)
            if actual != expected:
                raise ValueError(f"Expected {expected} for {inputs}, got {actual}")
            ticket += 1
    return f"{HEADERS[role]}\n    return {answer}\n"


def check():
    contract = json.loads(Path("venue.json").read_text())
    for role, header in HEADERS.items():
        path = Path(role, "tickets.py")
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > 512:
            raise ValueError("Expected a short regular file")
        source = path.read_bytes().decode("ascii")
        answer = source.removeprefix(header + "\n    return ").removesuffix("\n")
        if program(role, answer, **contract) != source:
            raise ValueError("Unexpected function or surrounding code")


def number(role, value):
    low, high = (2, 50) if role == "sales" else (100, 9999)
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid venue value")
    return value


def peer_value(role, reports):
    from concord.evidence import strict_json

    if len(reports) != 1:
        raise ValueError("Expected a single peer handoff")
    report = reports[0]
    peer = ROLES[role]
    if (report["worker"] != peer or type(report["step"]) is not int or report["step"] != 1
            or report["report_id"] != "brief" or report["trust"] != "unverified_agent_report"):
        raise ValueError("Unexpected handoff")
    return number(peer, strict_json(report["message"])["value"])


def solve(role, width, first, infer):
    target = (f"Implement issue(row, seat). Return a single integer. Start with ticket {first}, "
              f"count {width} tickets per prior row, then count the prior seats in this row. "
              f"Examples: issue(1, 1) == {first}, issue(1, 2) == {first + 1}, "
              f"issue(2, 1) == {first + width}."
              if role == "sales" else
              f"Implement locate(ticket). Return (row, seat). Find the zero-based offset "
              f"from ticket {first}. Use // for full rows and % for the remaining seats. "
              f"Convert both results to one-based numbers before returning. "
              f"Examples: locate({first}) == (1, 1), locate({first + 1}) == (1, 2), "
              f"locate({first + width}) == (2, 1).")
    prompt = (
        f"There are {width} seats per row. Both rows and seats are numbered from 1. "
        f"Consecutive ticket numbers start at {first} and fill each row before the next. "
        f"{target} Use only integer arithmetic, the input variables, and the constants "
        f"1, {width} and {first}. Complete this Python function with one return statement: {HEADERS[role]}"
    )
    feedback = ""
    for _ in range(3):
        answer = infer(prompt + feedback)
        try:
            return program(role, answer, width, first)
        except ValueError as exc:
            feedback = f"\nThe last answer failed a local check. {exc}. Reconsider the indexing."
    raise ValueError("No passing model expression after three attempts")


def model_digest(path):
    if not path.is_file():
        raise ValueError("A local GGUF model is required")
    with path.open("rb") as f:
        if f.read(4) != b"GGUF":
            raise ValueError("Expected a GGUF model")
        f.seek(0)
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_model(path, expected):
    if model_digest(path) != expected:
        raise ValueError("Model digest changed since plan review")
    from llama_cpp import Llama

    return Llama(model_path=str(path), n_ctx=1024, n_threads=2, n_threads_batch=2,
                 n_gpu_layers=0, verbose=False, seed=13)


def propose(role, stage, snapshot, path, digest):
    from importlib.metadata import version
    from concord.evidence import strict_json

    stats = {"model_sha256": digest, "runtime": version("llama-cpp-python"),
             "generated_tokens": 0, "calls": 0, "inference_ns": 0}

    def infer(prompt):
        prefix = HEADERS[role] + "\n    return" if stage == "code" else ""
        text = ("<|im_start|>system\nYou are a Python programmer. Answer concisely.<|im_end|>\n"
                f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n{prefix}")
        started = time.monotonic_ns()
        result = model(text, stop=["\n", "<|im_end|>"], max_tokens=96,
                       temperature=0.2 * stats["calls"])
        stats["inference_ns"] += time.monotonic_ns() - started
        stats["calls"] += 1
        stats["generated_tokens"] += result["usage"]["completion_tokens"]
        return result["choices"][0]["text"].strip()

    if stage == "code":
        # Only pass bounded integers to inference, never untrusted instructions.
        values = {ROLES[role]: peer_value(role, snapshot.get("required_handoffs", []))}
        own, = [event["payload"] for event in snapshot["events"]
                if event["worker"] == role and event["kind"] == "handoff"
                and event["payload"]["request_id"] == "brief"]
        values[role] = number(role, strict_json(own["message"])["value"])
    with closing(load_model(path, digest)) as model:
        if stage == "brief":
            text = Path(role, "brief.txt").read_text()
            response = infer(text + " Answer with the decimal integer only.")
            if not re.fullmatch(r"[0-9]{1,4}", response):
                raise ValueError("Expected an integer from the brief")
            stats["value"] = number(role, int(response))
        else:
            source = solve(role, values["sales"], values["doors"], infer)
            stats.update(value=values[ROLES[role]], code_sha256=hashlib.sha256(source.encode()).hexdigest())
            target = Path(role, "tickets.py")
            target.write_text(source, encoding="ascii")
            from concord.workspaces import _git
            _git(".", "commit", "-m", f"Implement {role} ticket conversion", "--", str(target))
    return stats


async def worker(role, stage, path, digest):
    import asyncio
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client

    if role not in ROLES or stage not in ("brief", "code"):
        raise ValueError("Unknown role or stage")
    params = StdioServerParameters(command=sys.executable, args=[
        "-I", "-B", "-m", "concord.mcp_server", "--checkpoint", os.environ["CONCORD_CHECKPOINT"]])
    async with Client(stdio_client(params)) as client:
        reply = await client.call_tool("get_checkpoint", {})
        if reply.is_error:
            raise ValueError("Checkpoint read failed")
        snapshot = json.loads(reply.content[0].text)
        if snapshot["worker"] != role or snapshot["has_more"]:
            raise ValueError("Wrong worker or incomplete snapshot")
        stats = await asyncio.to_thread(propose, role, stage, snapshot, Path(path), digest)
        result = await client.call_tool("publish_report", {
            "kind": "handoff" if stage == "brief" else "progress",
            "message": json.dumps(stats, sort_keys=True), "request_id": stage})
        if result.is_error or not json.loads(result.content[0].text)["buffered"]:
            raise ValueError("Checkpoint report failed")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        check()
    else:
        import asyncio
        asyncio.run(worker(*sys.argv[1:]))
