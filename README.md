# bill_splitter

![test](https://github.com/s25c1059wk-hue/bill_splitter/actions/workflows/test.yml/badge.svg)

複数人の立替記録から各自の収支を集計し、最小の送金回数で精算する手順を求めるROS 2パッケージです。

## ノード

### `expense_ledger`

立替記録を受け取り、各メンバーの収支バランス（受取が正、支払が負）を整数単位で集計して配信するノードです。割り切れない端数はメンバー名順に1円ずつ配分し、全員の収支合計が常に0になるように計算します。

- サブスクライブするトピック
  - `/expense`（`std_msgs/msg/String`）: 立替データ。簡易形式 `支払者:金額:対象者1,対象者2,...` またはJSON形式 `{"payer": "Alice", "amount": 3000, "members": ["Alice", "Bob", "Carol"]}` に対応
- パブリッシュするトピック
  - `/balances`（`std_msgs/msg/String`）: 各メンバーの収支バランスをJSON形式で配信（例: `{"Alice": 2000, "Bob": -1000, "Carol": -1000}`）
- サービス
  - `/undo_expense`（`std_srvs/srv/Trigger`）: 直前に登録した立替記録を1件取り消し、収支を再配信
  - `/reset_ledger`（`std_srvs/srv/Trigger`）: 登録済みの立替記録をすべて消去し、空の収支を配信

### `settlement_solver`

収支バランスを受け取り、最小の送金回数で全員の過不足を解消する送金手順を計算して配信するノードです。同じ金額で相殺できるペアを先に処理したうえで、残りが12人以下の場合は部分集合分割により最小回数を厳密に求めます（13人以上の場合は貪欲法で計算します）。

- サブスクライブするトピック
  - `/balances`（`std_msgs/msg/String`）: 各メンバーの収支バランス（JSON形式）
- パブリッシュするトピック
  - `/settlement`（`std_msgs/msg/String`）: 精算手順（`送金元 -> 送金先: 金額` 形式、不要時は `No transfers needed`）
  - `/transfer_count`（`std_msgs/msg/Int32`）: 必要な送金回数
- サービス
  - `/get_settlement`（`std_srvs/srv/Trigger`）: 最新の精算手順をレスポンスの `message` として返却

## 使い方

### ノードの起動

2つのノードをまとめて起動します。

```bash
$ ros2 launch bill_splitter bill_splitter.launch.py
```

各ノードを別々の端末で個別に起動することもできます。

```bash
端末1$ ros2 run bill_splitter expense_ledger
端末2$ ros2 run bill_splitter settlement_solver
```

### 立替の登録と精算結果の確認

ノードを起動した状態で、別の端末から `/expense` に立替データを送信します。

```bash
$ ros2 topic pub --once /expense std_msgs/msg/String "{data: 'Alice:3000:Alice,Bob,Carol'}"
$ ros2 topic pub --once /expense std_msgs/msg/String "{data: 'Bob:1500:Alice,Bob,Carol'}"
```

送信するたびに `/settlement` と `/transfer_count` に最新の精算結果が配信され、起動端末のログにも表示されます。サービスから最新の精算結果を取得することもできます。

```bash
$ ros2 service call /get_settlement std_srvs/srv/Trigger
requester: making request: std_srvs.srv.Trigger_Request()

response:
std_srvs.srv.Trigger_Response(success=True, message='Carol -> Alice: 1500')
```

直前の記録を取り消す場合や、最初からやり直す場合は次のサービスを呼び出します。

```bash
$ ros2 service call /undo_expense std_srvs/srv/Trigger
$ ros2 service call /reset_ledger std_srvs/srv/Trigger
```

## 必要なソフトウェア

- ROS 2 Jazzy Jalisco
  - 使用パッケージ: `rclpy`、`std_msgs`、`std_srvs`、`launch_ros`
- Python 3（標準ライブラリのみを使用しており、追加のライブラリは不要）

## テスト環境

- Ubuntu 24.04 LTS
- ROS 2 Jazzy Jalisco

## ライセンス

- このソフトウェアパッケージは、3条項BSDライセンスの下、再頒布および使用が許可されます。
- © 2026 s25c1059wk-hue
