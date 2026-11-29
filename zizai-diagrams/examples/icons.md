:: graph swimlane
# データ分析と共有
::: lane L01 label="データ担当"
node A label="データ保存" icon=gcp.storage
node B label="データ抽出" icon=gcp.bigquery
:::
::: lane L02 label="分析担当"
node C label="集計" icon=ms.excel
node D label="資料作成" icon=ms.ppt
:::
::: lane L03 label="依頼者"
node E label="結果共有" icon=slack
:::
A -> B -> C -> D -> E
:: graph swimlane

:: graph bpmn
# 分析エージェント開発
node A label="設計・実装" icon=kiro
node B label="データ加工" icon=python
node C label="SQL検証" icon=duckdb
node D label="コード管理" icon=github
node E label="API配信" icon=gcp.cloudrun
A -> B -> C -> D -> E
:: graph bpmn
