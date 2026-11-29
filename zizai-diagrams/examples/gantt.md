:: graph gantt

# 開発ロードマップ

::: period P01 label="2026年" weight=1
period P01_1 label="1Q"
period P01_2 label="2Q"
period P01_3 label="3Q"
period P01_4 label="4Q"
:::

::: period P02 label="2027年" weight=1
period P02_1 label="上期" weight=1
period P02_2 label="下期" weight=2
:::

::: period P03 label="2028～2030年" weight=1.5
period P03_1 label="2028年"
period P03_2 label="2029年"
period P03_3 label="2030年"
:::

::: lane L01 label="要件定義"
bar A label="仕様策定" start=P01_1 end=P01_2
:::

::: lane L02 label="データ基盤"
bar B label="基盤構築" start=P01_2 end=P02_1 icon=gcp.bigquery
:::

::: lane L03 label="機能開発"
bar C label="エンジン実装" start=P01_3 end=P02_2 class=important icon=python
bar D label="追加機能開発" start=P03_1 end=P03_2
:::

::: lane L04 label="品質管理"
bar E label="テスト・検証" start=P02_1 end=P03_1
bar F label="運用準備" start=P02_2 end=P03_2
:::

::: lane L05 label="運用・改善"
bar G label="継続的な改善" start=P03 end=P03
:::

:: graph gantt
