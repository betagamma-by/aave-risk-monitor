# Aave V3 Liquidation Risk Monitor

**Ethereum Mainnet · Python · Streamlit · The Graph · Aave Oracle · On-chain validation**

[**Open the live dashboard**](https://aave-risk-monitor-beta-gamma.streamlit.app/) · [**Source code**](https://github.com/betagamma-by/aave-risk-monitor)

An open-source monitor for **sampled Aave V3 borrowers**. It computes borrower Health Factors (HF), shows collateral/debt exposure, explores hypothetical asset-price shocks, and compares selected off-chain baseline HF calculations with Aave Pool results at the same Ethereum block.

> **Scope:** This is a research and monitoring tool, **not a full-population liquidation feed, execution bot, executable liquidation quote or forecast**. A borrower can become eligible for liquidation when HF < 1.00, but transaction success and profitability depend on additional protocol and market conditions.

## What the dashboard shows

- **Sampled borrower risk:** monitored positions grouped by Health Factor, with clear sample coverage and omitted-position counts.
- **Block-aligned inputs:** borrower positions from The Graph, Aave Oracle prices, and risk/configuration inputs requested at one selected historical Ethereum block in normal live mode.
- **Scenario analysis:** single-asset shocks, multi-asset presets and custom percentage changes. Simulated HF is distinct from the observed baseline HF.
- **Indicative liquidation exposure:** selected debt asset and eligible collateral asset, modeled close factor, repayable debt, collateral seizure, gross bonus, protocol fee and net bonus **before execution costs**.
- **Optional on-chain HF comparison:** fetch historical and current `Aave Pool.getUserAccountData()` for a selected wallet, and show its relationship to the monitor's baseline and hypothetical stressed HF.
- **Read-only recovery mode:** a saved GitHub snapshot is displayed if a recoverable live-fetch failure occurs. Stress simulations and liquidation exposure are disabled in this mode.

## Architecture

```text
                        Ethereum Mainnet
                     /                    \
          The Graph subgraph          Ethereum RPC
           borrower/reserve          Aave Oracle, Pool,
             indexed data            reserve configurations
                     \                    /
                      \                  /
                    historical block alignment
                              |
                 balance verification + accrual
                              |
                 baseline positions / HF engine
                              |
                        Streamlit dashboard
                       /       |          \
                  risk view  scenarios  optional on-chain HF check

               Separate scheduled GitHub Actions job
                              |
                 saved snapshots on `data` branch
                              |
                 read-only fallback on live outage
```

### Data coverage

Borrower discovery is **sample-based**: the application selects up to **8 reserves** and up to **60 borrower candidates per reserve**, then deduplicates wallets and loads their reserve exposures. This is **not a census** of all Aave V3 borrowers, and aggregate counts and debt figures apply only to the monitored sample. Candidate ranking occurs within reserves, not across the entire protocol. Wallets excluded for missing required pricing or the configured minimum debt threshold are reported separately.

### Health Factor and categories

A simplified relationship is:

`HF = liquidation-threshold-adjusted collateral value / outstanding debt value`

Borrower collateral eligibility, asset-specific thresholds, eMode where applicable, accrued balances and protocol-specific debt handling matter. The application uses Aave Oracle prices for the risk calculations rather than assuming a generic market-price feed is equivalent.

- **HF < 1.00:** liquidation-eligible according to the HF condition.
- **1.00 ≤ HF < 1.05:** near liquidation.
- **1.05 ≤ HF < 1.20:** high risk.
- **1.20 ≤ HF < 1.50:** elevated risk.
- **HF ≥ 1.50:** lower risk, **not risk-free**.

Except for Aave's HF < 1.00 liquidation boundary, these category cutoffs are **monitor-defined heuristics**, not official Aave classifications. Wallet-level HF is displayed with six decimals; the underlying calculations are not rounded to six decimals.

## Validation and reliability

At the v1.0 release checkpoint (November 2026):

- **189 automated tests passed** on local `main` (one non-blocking `anyio`/pytest deprecation warning).
- A deterministic **30-wallet sample** at historical Ethereum block **26,426,043** matched the Aave Pool baseline HF within **0.1% relative error** in all 30 cases. This validates the *sampled baseline comparisons*, **not** all borrowers or hypothetical stress executions.
- On-chain historical checks confirm tiny negative indexed debt and aToken collateral balances are zero before normalizing dust. Inconsistency or verification failure raises a data-integrity error instead of silently using incorrect inputs.
- Snapshot-block alignment and recovery-mode restrictions have regression coverage.

**What these tests do not establish:** full-market accuracy, historical backtest accuracy, an Aave `liquidationCall()` execution guarantee, realized liquidator profitability, or continuous on-chain monitoring.

## Run locally

Requires **Python 3.11** and access to an Ethereum Mainnet RPC endpoint and The Graph API.

```bash
 git clone https://github.com/betagamma-by/aave-risk-monitor.git
 cd aave-risk-monitor
 python3.11 -m venv venv
 source venv/bin/activate   # Windows: venv\Scripts\activate
 python -m pip install -r requirements.txt
```

Create a local `.env` file in the repository root (do not commit it):

```dotenv
ETH_RPC_URL=your_ethereum_rpc_url
GRAPH_API_KEY=your_graph_api_key
AAVE_POOL_ADDRESS=your_mainnet_aave_v3_pool_address
AAVE_ORACLE_ADDRESS=your_mainnet_aave_oracle_address
```

Use addresses from authoritative Aave deployment references; the application must target Ethereum Mainnet. Launch:

```bash
python -m streamlit run app.py
```

Run regression tests (requires `pytest`, which is installed separately in CI):

```bash
python -m pip install pytest
python -m pytest tests/ -q
```

For Streamlit Community Cloud, configure the same four names as **secrets in the app's deployment settings**. Never publish RPC credentials or API keys in GitHub, screenshots, logs or client-side controls.

## Recovery snapshots: an important limitation

A separate scheduled GitHub Actions workflow generates saved position snapshots in this repository's **`data` branch**. The reader validates snapshot structure and metadata before using one as an outage fallback.

**These saved snapshots currently use an older collection methodology.** Their metadata records the collection time and surrounding Ethereum/subgraph block observations but explicitly notes that not every source read is guaranteed to have been pinned to one block. Accordingly, recovery mode reports the **snapshot capture time**, not a falsely precise single source block, and disables stress simulations and indicative liquidation execution analysis.

This differs from the normal live-dashboard pipeline, which uses a selected common historical block for its input sources.

## Simulation limitations

- Price shocks are **hypothetical assumptions**, not price predictions.
- The selected collateral to seize can differ from the asset subjected to the price shock; the hypothetical liquidation is modeled for a chosen eligible collateral/debt pair.
- The reported net liquidation bonus is **before gas, slippage, flash-loan fees, adverse price execution and other operational costs**.
- Modeled close factor and collateral availability may cap repayable debt; a **100% close factor** does not mean every asset/liability necessarily gets fully liquidated.
- Results are for research/education and should not be treated as trading instructions or financial advice.

## Project layout

| Component | Role |
| --- | --- |
| `app.py` | Streamlit dashboard, risk views and scenario interaction |
| `data_fetcher.py` | Indexed borrower data, Aave Oracle inputs and HF preparation |
| `current_wallet_verification.py` | Historical/current on-chain Aave Pool account checks |
| `historical_collateral_verification.py` | Block-pinned collateral-dust verification |
| `wallet_hf_comparison.py` | Off-chain vs on-chain HF comparison metrics |
| `recovery.py`, `f11_fallback.py` | Live-data fallback and saved snapshot loading |
| `f11_snapshot.py` | Scheduled GitHub recovery snapshot production |
| `tests/` | Regression tests and safety checks |
| `.github/workflows/` | Automated tests and scheduled snapshot workflow |

## Technology

Python 3.11 · Streamlit · pandas · Plotly · web3.py · The Graph · Aave V3 Oracle/Pool contracts · GitHub Actions · PyArrow.

## Project status

**v1.0 publicly deployed** as of November 2026, with F11–F20 development milestones merged. New work should follow observed production issues, empirical validation needs and user feedback, rather than implying that all on-chain liquidation behavior has been exhaustively validated.

**Links:** [Dashboard](https://aave-risk-monitor-beta-gamma.streamlit.app/) · [Repository](https://github.com/betagamma-by/aave-risk-monitor) · [Aave docs](https://aave.com/docs) 
