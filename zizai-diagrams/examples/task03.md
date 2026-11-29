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
