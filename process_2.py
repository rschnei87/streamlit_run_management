import argparse
import json
import time


parser = argparse.ArgumentParser()
parser.add_argument("--config", required=True)
args = parser.parse_args()

with open(args.config) as config_file:
    config = json.load(config_file)

print("process 2 config", json.dumps(config, sort_keys=True), flush=True)

for i in range(11):
    print("process 2", i, flush=True)
    time.sleep(1)
