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

:: graph bpmn
# データ抽出

start S01
node D01 label="テーブル特定"
node D02 label="SQL作成"
node D03 label="ドライラン"
node D04 label="SQL修正"
node D05 label="SQL実行"
check G01 label="実行可能？"
end E01
S01 -> D01 -> D02 -> D03 -> G01
G01 -> D05 label="OK"
G01 -> D04 label="NG"
D04 -> D03
D05 -> E01
:: graph bpmn
