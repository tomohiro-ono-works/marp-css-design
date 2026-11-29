:: graph swimlane
# データ分析業務

::: lane L01 label="依頼者"
node T01 label="分析依頼"
node T06 label="結果確認"
:::

::: lane L02 label="データ担当"
node T02 label="要件整理"
node T03 label="データ抽出" detail="task03.md" class=important
:::

::: lane L03 label="分析担当"
node T04 label="データ分析"
node T05 label="資料作成"
:::

T01 -> T02 -> T03 -> T04 -> T05 -> T06
:: graph swimlane
