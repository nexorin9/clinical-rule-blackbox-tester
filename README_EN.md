# clinical-rule-blackbox-tester

A black-box regression testing tool for HIS/CDSS rule engines. The IT department can import standardized test cases (HIS input format + expected output) to batch-verify whether rule changes introduce new medication errors or permission conflicts, without reading code.

## Core Modules

- **Test Case Library Management** (`case_library/`): Add/delete/query/version test cases, supports JSON/YAML formats
- **Adapter Layer** (`adapters/`): Adapter interfaces for different HIS vendors
- **Black-box Execution Engine** (`engine/`): Batch execution of test cases with concurrency support
- **Report Generator** (`reporter/`): JSON and HTML dual-format defect reports + JSONL audit logs
- **REST API + Typer CLI**: Dual interfaces, supports IT department local PoC and private deployment

## Target Roles

- **IT Department**: Black-box verification of rule changes
- **Clinical Pharmacist**: Test case collaboration
- **Medical Affairs Department**: Compliance documentation

## Quick Start

```bash
pip install -r requirements.txt
python -m src.cli --help
```

## Deployment

Docker and docker-compose are supported. See the deployment section below.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
