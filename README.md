# ETF Daily Assistant Version2

ETFを毎日評価し、Slackへ「今日は何をすべきか」だけを通知するAIアシスタントです。

このプロジェクトは自動売買を行いません。証券口座へのログイン、発注、売買指示はありません。通知内容は、事前に決めたルールに基づく評価であり、最終判断は人間が行います。

## 構成

```text
.
├── .github/workflows/daily-etf-assistant.yml
├── config.example.json
├── requirements.txt
├── src
│   ├── app.py
│   ├── charts.py
│   ├── config.py
│   ├── constants.py
│   ├── data.py
│   ├── evaluate_qqq.py
│   ├── models.py
│   ├── state.py
│   └── engine
│       ├── evaluator.py
│       ├── entry.py
│       ├── indicators.py
│       ├── notifier.py
│       └── score.py
└── tests
```

`evaluate_qqq.py` は互換性のため名前を残していますが、Version2では複数ETFを評価します。

## セットアップ

Python 3.10.20を使います。

```bash
cd /Users/tomohirokawano/Documents/10.ETF
pyenv local 3.10.20
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Slack設定

Slack Incoming Webhook URLを環境変数に設定します。

```bash
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
```

または `.env` を作成して保存します。

```bash
cp .env.example .env
```

`.env` の `SLACK_WEBHOOK_URL` にWebhook URLを設定してください。`.env` は `.gitignore` 済みです。

WebhookだけではローカルPNGをSlackへ直接アップロードできません。チャート画像もSlackへ送る場合は、Slack AppのBot Tokenと投稿先チャンネルIDを追加します。

```bash
export SLACK_BOT_TOKEN="xoxb-..."
export SLACK_CHANNEL_ID="C0123456789"
```

Bot Tokenにはファイルアップロードに必要なSlack権限を付与してください。設定がない場合でも、PNGは `charts/` に生成され、Slack本文にファイルパスが表示されます。

## config設定

設定ファイルを作成します。

```bash
cp config.example.json config.json
```

例:

```json
{
  "timezone": "Asia/Tokyo",
  "chart_dir": "charts",
  "state_path": ".runtime/state.json",
  "notification_mode": "always",
  "investment": 500000,
  "investment_currency": "JPY",
  "fx_rate": 150.0,
  "symbols": [
    {
      "symbol": "QQQ",
      "entry_price": null
    },
    {
      "symbol": "SMH",
      "entry_price": 520
    },
    {
      "symbol": "SOXX",
      "entry_price": null
    },
    {
      "symbol": "IWM",
      "entry_price": null
    }
  ]
}
```

`entry_price` が `null` のETFは未保有として買い候補だけを評価します。数値が入っているETFは保有中として、保有継続、利確候補、損切り警戒も評価します。

`notification_mode` はSlack通知頻度です。

- `always`: 毎回、ETFランキングと評価結果をSlack通知します
- `changes_only`: 買い候補化、利確条件到達、20日線割れなど、状態変化がある時だけ通知します

`investment` は1銘柄あたりの推奨投資額です。米国ETFを円資金で計算する場合は、`investment_currency` を `JPY`、`fx_rate` を概算の円/ドルレートにします。小数株には対応せず、整数株だけで購入可能数量と余力を計算します。

日本ETF、米国ETF、個別株、暗号資産へ広げる場合も `symbols` に追加します。yfinanceで取得できるシンボルであれば同じ評価エンジンを使えます。

## ローカル実行

```bash
source .venv/bin/activate
python src/evaluate_qqq.py
```

週間レポートを強制的に確認する場合:

```bash
REPORT_MODE=weekly python src/evaluate_qqq.py
```

毎日評価を強制する場合:

```bash
REPORT_MODE=daily python src/evaluate_qqq.py
```

## GitHub Actions

[.github/workflows/daily-etf-assistant.yml](.github/workflows/daily-etf-assistant.yml) は毎日UTC 22:00、日本時間7:00ごろに実行されます。

```yaml
schedule:
  - cron: "0 22 * * *"
```

手動実行は `workflow_dispatch` に対応しています。

状態変化検知のため、`.runtime/state.json` をGitHub Actions cacheで復元・保存します。`notification_mode` が `changes_only` の場合は、前回評価と比較して条件に該当した場合だけSlack通知します。`always` の場合は、状態変化がなくても毎回Slack通知します。

## GitHub Secrets

GitHubの `Settings` → `Secrets and variables` → `Actions` で設定します。

- `SLACK_WEBHOOK_URL`: 必須。Slack Incoming Webhook URL
- `CONFIG_JSON`: 任意。`config.json` をSecretとして渡したい場合に設定
- `SLACK_BOT_TOKEN`: 任意。チャートPNGをSlackへアップロードする場合
- `SLACK_CHANNEL_ID`: 任意。チャートPNGをアップロードするチャンネルID

`CONFIG_JSON` には `config.example.json` と同じJSONを1行または複数行で登録できます。買値をリポジトリに置きたくない場合に使います。

## 評価ルール

未保有ETFは、以下を満たすと「買い候補」です。

- 終値 > 20MA
- 終値 > 100MA
- 終値が当日を含まない過去5営業日の高値を更新

保有中ETFは、買値からの損益率も見ます。

- +12%以上: 利確候補
- -4%以下: 損切り警戒
- 20MAより上、利確・損切り条件未達: 保有継続

RSIだけで売買判定はしません。RSI 70以上は過熱気味、30以下は売られすぎとして参考情報に表示します。

MACDは以下を表示します。

- MACDゴールデンクロス
- MACDデッドクロス
- MACD強気または弱気

## 推奨エントリー価格

各ETFについて、現在価格とは別に3つの候補価格を算出します。

- 推奨1: 20MA押し目。上昇トレンド中に20MA付近まで待つ候補
- 推奨2: サポート。直近安値、ピボット、出来高の多い価格帯、スイング安値から現在価格に最も近い支持線
- 推奨3: ブレイクアウト。過去5営業日高値を上回る価格。10セント単位に切り上げ

各候補には `◎ / ○ / △` の評価、Entry、Stop、Target、Risk、Reward、RRを表示します。標準設定では損切り-4%、利確+12%なので、候補価格ごとのRRは基本的に3.0です。将来、損切り幅や利確幅を変えた場合も同じ計算器で評価できます。

Slackには「現在買うべきか」を必ず表示します。

- 結論: 買い候補
- 結論: 今日は待ち

理由には、20MA乖離、RR、高値更新、MACD、押し目待ちなどを表示します。

## 点数の意味

100点満点で評価します。点数配分は [src/constants.py](src/constants.py) の `SCORE_WEIGHTS` で変更できます。

- 20MAより上: +20点
- 100MAより上: +20点
- 5日高値更新: +20点
- 終値が20MAから離れすぎていない: +10点
- 出来高が20日平均より多い: +10点
- RSIが70未満: +10点
- トレンド継続: +10点
- MACDが強気: +10点
- RRが2.0以上: +10点
- 20MA乖離が適正: +10点
- 100MA乖離が適正: +5点
- 現在価格が推奨1に近い: +10点
- エントリーしやすさ: +5点

合計は100点で上限をかけています。

星評価:

- 81から100点: ★★★★★
- 61から80点: ★★★★☆付近
- 41から60点: ★★★☆☆付近
- 低スコアほど星が少なくなります

## 通知条件

`notification_mode` が `always` の場合、毎日7:00ごろにETFランキングと評価結果をSlack通知します。

`notification_mode` が `changes_only` の場合、毎日は評価しますが、Slack通知は以下の状態変化がある場合だけです。

- 買い候補になった
- 買い候補ではなくなった
- 利確条件到達
- 損切り条件到達
- 20日線割れ
- 100日線割れ
- エラー

毎週土曜日は、状態変化がなくても週間レポートを通知します。

## Slack通知内容

通常通知ではETFランキングを表示します。

```text
ETFランキング

① SMH
★★★★★
95点
結論
買い候補
理由
20MA付近
RR 3.0

現在価格
530.20
----------------
推奨1
20MA押し目
526.80
RR 3.0
◎
Entry 526.80 / Stop 505.73 / Target 590.02
Risk 4% / Reward 12%
推奨投資額: 500,000円
購入可能: 6株
余力: 約25,880円
----------------
AIコメント
現在は100MA・20MAともに上向きの強い上昇トレンドです。
```

週間レポートでは、今週の騰落率、星評価、判定、理由をETFごとに表示します。

## チャート

毎回 `matplotlib` でPNGを生成します。

表示内容:

- 終値
- 20MA
- 100MA
- 現在価格
- 推奨1
- 推奨2
- 推奨3
- 買値
- 利確ライン
- 損切りライン

出力先は `config.json` の `chart_dir` で変更できます。

## テスト

```bash
source .venv/bin/activate
pytest
```

テストでは外部APIやSlackに接続せず、評価ロジック、指標計算、状態変化検知を確認します。

## 将来の拡張方法

新しい指標は `src/engine/indicators.py` に追加します。

点数配分を変える場合は `src/constants.py` の `SCORE_WEIGHTS` と `src/engine/score.py` を更新します。

判定ラベルを変える場合は `src/engine/evaluator.py` を更新します。

通知形式を変える場合は `src/engine/notifier.py` を更新します。

データ取得元を増やす場合は `src/data.py` にプロバイダを追加し、将来的にはインターフェース化できます。日本株、ETF、個別株、暗号資産へ拡張しやすいように、評価エンジンはシンボル種別に依存しない構成にしています。

## 免責事項

このツールは投資判断の補助を目的とした、事前ルールに基づく評価ツールです。売買推奨、投資助言、自動売買システムではありません。実際の投資判断は、ご自身の責任で行ってください。市場データの遅延、欠損、API仕様変更、計算誤差などにより、通知内容が実際の市場状況と異なる可能性があります。
