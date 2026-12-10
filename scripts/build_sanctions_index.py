import json

KEPT_SCHEMAS = {"Organization", "Company", "LegalEntity"}
entries = []

with open("data/entities.ftm.json", encoding="utf-8") as f:
    for line in f:
        entity = json.loads(line)
        if entity["schema"] not in KEPT_SCHEMAS:
            continue
        props = entity["properties"]
        entries.append({
            "id": entity["id"],
            "names": props.get("name", []) + props.get("alias", []),  # name + alias
            "sources": entity.get("datasets", []),      # datasets
            "programs": props.get("programId", []),    # programId
            "evidences": props.get("sourceUrl", []),    # evidence
        })

with open("data/sanctions_index.json", "w", encoding="utf-8") as out:
    json.dump(entries, out)
print(len(entries))