# clinical-rule-blackbox-tester

面向 HIS/CDSS 规则引擎的黑盒回归测试工具。信息科可导入标准化测试用例（HIS 输入格式 + 预期输出），批量验证规则变更是否引入新的用药错误或权限冲突，无需读代码。

## 核心模块

- **用例库管理** (`case_library/`)：用例的增加/删除/查询/版本化，支持 JSON/YAML 格式
- **适配器层** (`adapters/`)：支持不同 HIS 厂商的适配器接口
- **黑盒执行引擎** (`engine/`)：批量执行测试用例，支持并发
- **报告生成器** (`reporter/`)：JSON 和 HTML 双格式缺陷报告 + JSONL 审计日志
- **REST API + Typer CLI**：双接口，支持信息科本地 PoC 和私有化部署

## 目标岗位

- **信息科**：黑盒验证规则变更
- **临床药师**：用例协作
- **医务部**：合规举证

## 快速开始

```bash
pip install -r requirements.txt
python -m src.cli --help
```

## 部署

支持 Docker 和 docker-compose，详见下方部署小节。

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |