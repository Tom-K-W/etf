# QQQ Swing Trade Evaluation Tool

QQQの日足データを毎日取得し、事前に決めたルールに基づいて「買い候補 / 見送り / 保有継続 / 利確候補 / 損切り警戒」をSlackへ通知するPythonツールです。

実際の売買、自動発注、証券口座へのログインは行いません。通知は売買推奨ではなく、あくまでルール上の評価です。

## セットアップ方法

Python 3.10.20を用意し、依存ライブラリをインストールします。

```bash
pyenv local 3.10.20
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

設定ファイルを作成します。

```bash
cp config.example.json config.json
```

未保有の場合は `entry_price` を `null` のままにします。保有中の場合は買値を入力します。

```json
{
  "symbol": "QQQ",
  "entry_price": 500.0,
  "position_size": null,
  "timezone": "Asia/Tokyo"
}
```

`config.json` は買値を含む可能性があるため、公開リポジトリではコミットしない運用を推奨します。

## Slack Webhook URLの設定方法

1. Slack APIのIncoming Webhooksを有効にします。
2. 通知先チャンネルを選び、Webhook URLを発行します。
3. ローカル実行では環境変数に設定します。

```bash
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
```

## GitHub Secretsの設定方法

GitHubリポジトリの `Settings` → `Secrets and variables` → `Actions` → `New repository secret` から以下を登録します。

- `SLACK_WEBHOOK_URL`: Slack Incoming Webhook URL
- `ENTRY_PRICE`: 保有中の買値。未保有の場合は未設定でOK
- `POSITION_SIZE`: 任意。通知ロジックでは使用しませんが、管理用に設定できます

GitHub Actionsでは `secrets.SLACK_WEBHOOK_URL` を使ってSlackへ通知します。買値は `config.json` でも管理できますが、GitHub上ではSecretで管理する方が安全です。

## GitHub Actionsの実行時間の変更方法

[.github/workflows/daily-qqq-check.yml](.github/workflows/daily-qqq-check.yml) のcronを変更します。

現在は日本時間の朝7時ごろに実行されるよう、UTC 22:00に設定しています。

```yaml
schedule:
  - cron: "0 22 * * *"
```

GitHub ActionsのcronはUTC基準です。たとえば日本時間8時にしたい場合は、UTC 23:00なので `"0 23 * * *"` に変更します。

手動実行も `workflow_dispatch` で有効化済みです。GitHubのActions画面から `Run workflow` を押して実行できます。

## ローカル実行方法

```bash
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
python src/evaluate_qqq.py
```

設定ファイルのパスを変えたい場合は `CONFIG_PATH` を指定できます。

```bash
CONFIG_PATH=config.example.json python src/evaluate_qqq.py
```

環境変数は `config.json` より優先されます。

```bash
ENTRY_PRICE=500.0 python src/evaluate_qqq.py
```

## 判定ルール

### 買い候補

未保有で、以下をすべて満たす場合です。

- 終値 > 20日移動平均線
- 終値 > 100日移動平均線
- 終値が、当日を含まない直近5営業日のHighを上回る

### 見送り

未保有で、買い候補条件を満たさない場合です。

### 保有継続

保有中で、以下をすべて満たす場合です。

- 終値が20日移動平均線より上
- 買値から+12%未満
- 買値から-4%より上

### 利確候補

保有中で、買値から+12%以上の場合です。

### 損切り警戒

保有中で、買値から-4%以下の場合です。

## Slack通知内容

Slackには以下を通知します。

- 銘柄
- 評価日時
- 最新終値
- 20日移動平均
- 100日移動平均
- 過去5営業日高値
- 保有中なら買値
- 保有中なら損益率
- 判定結果
- 理由
- 注意書き: 「これは自動売買ではなく、事前ルールに基づく評価です」

データ不足、yfinance APIエラー、Slack送信エラーなどが発生した場合も、可能な範囲でSlackへエラー通知します。Slack送信自体が失敗した場合は標準出力のログで内容を確認できます。

## 免責事項

このツールは投資判断の補助を目的とした、事前ルールに基づく評価ツールです。売買推奨、投資助言、自動売買システムではありません。実際の投資判断は、ご自身の責任で行ってください。市場データの遅延、欠損、API仕様変更、計算誤差などにより、通知内容が実際の市場状況と異なる可能性があります。
