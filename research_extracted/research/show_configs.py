import json

with open(r"C:\Users\RAJ PATIL\Downloads\research\all_configs.json", "r", encoding="utf-8") as f:
    configs = json.load(f)

for k, v in configs.items():
    print(f"Tool: {k:<20} | tool_name: {v['tool']:<12} | subtool: {str(v['subtool']):<15} | limits: {v['fileLimits']}")
    print(f"   defaultOptions: {v['defaultOptions']}")
