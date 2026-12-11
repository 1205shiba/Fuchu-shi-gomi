# 府中市本町（A2地区）ごみメールリマインダー

府中市公式「令和8年度（2026年4月〜2027年3月）A2収集カレンダー」の実日付に基づき、次の時刻にメールを送ります。

- 毎日 20:00（Asia/Tokyo）：翌日の収集品目
- 毎日 07:00（Asia/Tokyo）：当日の収集品目

収集がない日は送信しません。祝日を機械的に除外せず、公式カレンダーに掲載された日（例：2027年1月11日、2月11日）も通知します。検証済み期間外は曜日から推測せず、エラーで安全に停止します。

## メールの内容

- 「今日／明日・日付・全品目」が分かる件名
- スマートフォンでも読みやすいレスポンシブHTML
- HTML非対応クライアント向けプレーンテキスト
- 「朝8時まで」、戸建て／集合住宅の排出場所、品目別の出し方
- 公式A2カレンダーへのリンク

品目カードの図形マーカーは、画像を読み込まなくても表示できる独自のHTML/CSS表現です。府中市の地域別カレンダーは[オープンデータ（CC BY 4.0）](https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/bunbetu_calendar/gomicalendar/gomicalender.html)ですが、PDFには広告等も含まれ、個々のイラストの権利範囲が明示されていません。[府中市サイトの著作権方針](https://www.city.fuchu.tokyo.jp/aboutweb/policy.html)も踏まえ、公式イラスト自体は転載せず、日程・品目データの出典とライセンスをメール内に表示します。

## 構成と安全対策

追加サーバー不要の GitHub Actions と Gmail SMTP（`smtp.gmail.com:587`、STARTTLS）を使用します。Pythonは標準ライブラリのみで動作します。

- cronは JST 07:00／20:00 相当と、その直後〜約2時間の短い catch-up のみ（昼間の毎時送信はしない）
- NOTICE は JST の朝窓（07–09）／夜窓（20–22）でのみ決定。窓外の schedule は送らない
- 対象日は必ず `Asia/Tokyo` で計算（`--scheduled` で遅延時の日付も復元）
- GitHub Actionsの`concurrency`とActions Cacheの送信済み記録で二重送信を防止
- メールには対象日・通知種別ごとの決定的な`Message-ID`と配送キーを付与
- Actionsの権限は`contents: read`だけ
- 外部ActionはタグでなくコミットSHAに固定
- 認証情報・宛先はリポジトリに置かずGitHub Secretsで管理

> GitHub Actionsの`schedule`は混雑時に遅れることがあります。遅れが朝07–09／夜20–22の外まで広がるとその回は送りません（昼に届いて時刻がおかしく見えるのを避けるため）。止まっているときは Actions で Enable 確認のうえ手動 `workflow_dispatch` してください。

### メールが来なかったときの復旧

1. **Actions → ごみ収集メール通知** が Enable か確認する。
2. **Run workflow** で不足分を手動送信する（Secrets は既存のまま）。
   - 今朝の当日分: `mode=send` / `notice=today` / `force_resend=true`
   - 今夜の翌日分: `mode=send` / `notice=tomorrow` / `force_resend=true`
3. 実行ログ／Summary を確認する。
   - **送信完了** → 受信箱を確認
   - **収集なし（メール未送信）** → その日は仕様どおり送らない（土日など）。障害ではない
   - **送信済みキャッシュでスキップ** → 既送。再送するなら `force_resend=true`
   - **送信窓外スキップ** → 遅延で朝07–09／夜20–22の外。手動 `send` で補完
4. 以降は Actions 履歴に `event: schedule` が定期的に出るか見る。出なければ workflow を一度 Disable→Enable し、必要ならこの workflow ファイルに小さな変更を push して schedule を再登録する。

## 初期設定

### 1. Googleアプリパスワードを準備

1. 送信元にするGoogleアカウントで2段階認証を有効にします。
2. Googleアカウントの「アプリ パスワード」を開き、メール送信用のアプリパスワードを発行します。
3. 通常のGoogleログインパスワードは使用しません。

### 2. GitHub Secretsを登録

リポジトリの **Settings → Secrets and variables → Actions → New repository secret** で登録します。

| Secret | 内容 | 例 |
|---|---|---|
| `GMAIL_USER` | 送信元のGmailアドレス | `sender@gmail.com` |
| `GMAIL_PASSWORD` | Googleアプリパスワード | 16文字のアプリパスワード |
| `GMAIL_TO` | 通知先。複数はカンマ区切り | `user@example.com` |

Secretsはログに出力しません。`GMAIL_PASSWORD`には通常のGoogleパスワードを登録しないでください。`GMAIL_TO`に住所・番地は不要です。

### 3. Actionsを有効化してプレビュー

1. **Actions → ごみ収集メール通知 → Run workflow** を開きます。
2. `mode: preview`、通知種別と対象日を選びます。
3. 実行後、Artifactsの`mail-preview-YYYY-MM-DD`をダウンロードし、`message.html`と`message.txt`を確認します。
4. 問題なければ、JST基準で「今日」または「明日」に該当する対象日に限り`mode: send`で手動送信テストをします。同じ対象日・通知種別・宛先集合の再実行は送信済み記録により抑止されます（ジョブは成功のまま「送信済みのためスキップ」になります）。`GMAIL_TO`を変更した直後の再テストは`force_resend: true`で再送できます。古い日付や先の日付の実送信は安全のため拒否します。

デフォルトブランチにマージされると定時実行されます。GitHub Actionsのcronはデフォルトブランチ上のワークフローだけが定期実行対象です。

## ローカルでのdry-run

Python 3.11以上を使用します。送信しないプレビューにはSecretsは不要です。

```bash
PYTHONPATH=src python3 -m waste_reminder.cli \
  --notice tomorrow \
  --service-date 2027-01-11 \
  --output-dir preview
```

`--service-date`を省略するとJSTの今日／明日を使います。preview/dry-runではGmail Secretsを読みません。実送信は環境変数を設定した上で`--send`を加えますが、通常はSecretsが保護されるGitHub Actionsから実行してください。

## テスト

追加パッケージなしで実行できます。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

祝日、年末年始、複数品目、JST日付境界、期間外のfail-closed、HTML／テキスト代替、dry-runを検証します。

## カレンダーの根拠と更新

- 対象地域：本町・南町・矢崎町（A2）
- 対象期間：2026年4月1日〜2027年3月31日
- [府中市公式 A2収集カレンダー PDF](https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/bunbetu_calendar/gomicalendar/gomicalender.files/R8_A2.pdf)
- 取得・照合時PDF SHA-256：`0408f62eba0e72b68e0a75eec009731aeb26e9e9e71cb22ee2880a2eeb8d740f`

`src/waste_reminder/calendar.py`は、このPDFの全12ページを月ごとに照合して年度内だけを固定しています。年度末までに次年度の公式PDFを確認し、全日付を更新してテスト・レビューを行う必要があります。公式情報が未公開、取得不能、判読不能の場合は推測で期間を延長しないでください。

## 主なファイル

- `.github/workflows/waste-reminder.yml`：定時・手動実行、二重送信防止
- `src/waste_reminder/calendar.py`：検証済み公式日付データ
- `src/waste_reminder/message.py`：HTML／テキストメール
- `src/waste_reminder/cli.py`：dry-run、プレビュー、Gmail SMTP送信
- `tests/`：自動テスト
