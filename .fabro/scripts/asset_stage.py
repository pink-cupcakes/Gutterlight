"""Reuse, generation handoff, processing, and provenance for asset runs."""
import shutil

from PIL import Image
from assets import inspect, process
from common import ROOT, Blocked, Rejected, digest, read, relative, workspace, write
from run_state import EVIDENCE, META, report


def request():
    return read(EVIDENCE / "contract.json")


def library(state):
    root = workspace(state["project"]["assets"]["library"])
    assets = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            with Image.open(path) as image:
                assets.append({"file": path.relative_to(ROOT).as_posix(), "format": image.format,
                               "size": list(image.size), "mode": image.mode})
        except (OSError, ValueError):
            continue
    write(EVIDENCE / "asset-library.json", assets)


def reuse(state):
    choice = read(EVIDENCE / "reuse.json")
    if set(choice) != {"file", "reason"} or not isinstance(choice["reason"], str) or not choice["reason"].strip():
        raise Blocked("Asset reuse assessment is missing its decision or rationale")
    name = choice["file"]
    if name is None:
        write(EVIDENCE / "asset-selection.json", {"mode": "generate", "reason": choice["reason"]})
        raise Rejected("No suitable asset identified in the library")
    if name not in {item["file"] for item in read(EVIDENCE / "asset-library.json")}:
        raise Blocked("Asset reuse decision references an unlisted asset")
    source = workspace(name)
    write(EVIDENCE / "asset-selection.json", {"mode": "reuse", "file": name})
    inspect(source, request(), raw=True)
    shutil.copyfile(source, EVIDENCE / "raw-image")
    write(EVIDENCE / "provenance.json", {"kind": "reused", "file": name, "reason": choice["reason"],
                                      "sha256": digest(source.read_bytes())})


def generation_budget(state):
    settings = request()
    selection = EVIDENCE / "asset-selection.json"
    if not selection.is_file():
        raise Blocked("Generation requires a valid asset-library assessment")
    limit = min(settings["max_generations"], state["task"]["limits"]["max_corrections"] + 1)
    if state["generations"] >= limit:
        report(state, "rejected", reasons=["Asset generation budget exhausted"])
        raise Blocked("Asset generation budget exhausted")
    state["generations"] += 1
    state["corrections"] = state["generations"] - 1
    write(META, state)
    for file in ("raw-image", "provenance.json", "visual_review.json", "candidate.json", "processed-image", "visual-observations.json"):
        (EVIDENCE / file).unlink(missing_ok=True)
    prompt = (ROOT / ".fabro/prompts/execution/generate-asset.md").read_text()
    (EVIDENCE / "generation-request.md").write_text(
        prompt + f"\nRequested asset: {settings['description']}\nArt direction: {settings['art_direction']}\n"
        f"Format: {settings['format']} {settings['width']}×{settings['height']}\n"
        f"Transparency: {settings['transparency']}\nAttempt: {state['generations']} of {limit}\n"
    )
    print("Upload one image and its provenance through the existing imagegen skill before continuing.")


def validate_raw(state):
    image = workspace(".factory-run/evidence/raw-image")
    provenance = read(workspace(".factory-run/evidence/provenance.json"))
    if provenance.get("kind") == "reused":
        if state["generations"] or provenance.get("file") != read(EVIDENCE / "reuse.json")["file"]:
            raise Rejected("Reuse provenance does not match the verified library selection")
    else:
        keys = ("skill", "model", "job_id", "prompt", "attempt")
        if (provenance.get("kind") != "generated" or any(not provenance.get(key) for key in keys)
                or provenance["skill"] != state["project"]["assets"]["skill"]
                or provenance["attempt"] != state["generations"] or not state["generations"]):
            raise Rejected("Generated image provenance is missing or inconsistent")
    content = image.read_bytes()
    if len(content) > 10_000_000 or provenance.get("sha256") != digest(content):
        raise Rejected("Image size or provenance digest failed validation")
    details = inspect(image, request(), raw=True)
    # Preserve a viewable preview for the visual reviewer.
    preview = EVIDENCE / ("preview." + {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[details["format"]])
    shutil.copyfile(image, preview)
    write(EVIDENCE / "candidate.json", {"artifact": f"sha256:{digest(content)}", "file": preview.name,
                                      "technical": details, "baseline": state["baseline"]})


def process_asset():
    settings = request()
    raw = EVIDENCE / "raw-image"
    reference = read(EVIDENCE / "candidate.json")["artifact"]
    if f"sha256:{digest(raw.read_bytes())}" != reference:
        raise Rejected("Raw asset changed after visual review")
    processed = EVIDENCE / "processed-image"
    process(raw, processed, settings)
    properties = inspect(processed, settings)
    name = relative(settings["filename"])
    target = workspace(name)
    if target.exists() and target.read_bytes() != processed.read_bytes():
        raise Rejected("Asset would overwrite a different existing file")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(processed, target)
    write(EVIDENCE / "asset-manifest.json", {"file": name, "properties": properties,
          "sha256": digest(target.read_bytes()), "reviewed_raw_artifact": reference,
          "processing": settings["processing"], "provenance": read(EVIDENCE / "provenance.json")})


def validate_processed():
    manifest = read(EVIDENCE / "asset-manifest.json")
    target = workspace(manifest["file"])
    if digest(target.read_bytes()) != manifest["sha256"]:
        raise Rejected("Processed asset changed since manifest creation")
    inspect(target, request())
    return "Processed asset passed format, dimensions, alpha, and applicable sprite checks."


def validate_observations():
    record = read(workspace(".factory-run/evidence/visual-observations.json"))
    artifact = read(EVIDENCE / "candidate.json")["artifact"]
    if set(record) != {"artifact", "observer", "observations"} or record["artifact"] != artifact:
        raise Rejected("Visual observations must reference the current preview")
    if (not isinstance(record["observer"], str) or not record["observer"].strip()
            or not isinstance(record["observations"], list) or not record["observations"]
            or any(not isinstance(item, str) or not item.strip() for item in record["observations"])):
        raise Rejected("Provide an observer and concrete observations from the preview")
