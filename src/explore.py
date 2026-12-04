from itertools import islice
from datasets import load_dataset
import json

DATASET = "Winuim/invoice-sft-dataset"

# TODO 1: load the dataset
ds = load_dataset(DATASET, split="train", streaming=True)
print(ds)

# TODO 2: first record and its keys
first = next(iter(ds))
print(first.keys())

# TODO 3: loop over the first 5 records using islice
#   for each record, loop over its key/value pairs and print:
#     - the key
#     - type(value).__name__
#     - a short preview: first ~200 chars of str(value)
#   skip printing image values (hint: check the type, or if the key contains "image")



# TODO 4: find which keys hold the OCR text and the JSON label,
#   then print those two in FULL for one annotated record

# TODO 3: inspect the first 5 records
for i, record in enumerate(islice(ds, 5)):
    messages = record["messages"]
    print(f"\nRECORD {i} — {len(messages)} turns")
    for turn in messages:
        role = turn["role"]
        content = turn["content"]
        print(f"\n--- {role} ({type(content).__name__}, {len(str(content))} chars) ---")
        if role == "assistant":
            print(content)                 # full label
        else:
            print(str(content)[:500])      # preview only
    print("=" * 60)

# TODO 4: one record in full, with the label pretty-printed
record = next(iter(ds))
for turn in record["messages"]:
    if turn["role"] == "user":
        print("\n##### FULL OCR TEXT #####\n")
        print(turn["content"])
    elif turn["role"] == "assistant":
        print("\n##### LABEL (pretty) #####\n")
        try:
            print(json.dumps(json.loads(turn["content"]), indent=2))
        except json.JSONDecodeError:
            print("Not valid JSON:\n", turn["content"])