:: graph gantt
# スケジュール
::: period Y24 label="2024年3月期" weight=1
period Y24Q1 label="1Q"
period Y24Q2 label="2Q"
period Y24Q3 label="3Q"
period Y24Q4 label="4Q"
:::
::: period Y25 label="2025年3月期" weight=1 class=focus
period Y25Q1 label="1Q"
period Y25Q2 label="2Q"
period Y25Q3 label="3Q"
period Y25Q4 label="4Q"
:::
::: period Y26_31 label="2026年3月期～2031年3月期" weight=1.045
period Y26 label="　"
period Y27 label="　"
period Y28 label="　"
period Y29 label="　"
period Y30 label="　"
period Y31 label="　"
:::
::: lane grant label="経済産業省\n助成金"
bar grant1 label="130億円規模の計画認定\n（第1次投資計画）" start=Y24Q1:0.78 end=Y24Q1:0.78 class="marker grant1"
bar grant2 label="1,000億円の計画認定（4月）\n（第2次投資計画）" start=Y25Q1:0.20 end=Y25Q1:0.20 class="marker grant2"
:::
::: lane launch label="サービス\nローンチ"
bar launch1 label="第1弾\nベアメタルシリーズ\n提供開始" start=Y24Q4:0.18 end=Y24Q4:0.18 class="marker launch"
bar launch2 label="クラウドシリーズなど\n（時間課金・GPU単位）提供開始予定" start=Y25Q1:0.45 end=Y25Q4:0.97 class="pink planned"
:::
::: lane gpu label="GPU調達"
bar gpu1 label="GPU合計2000基の増強\n（2024年6月に完了予定）" start=Y24Q3:0.05 end=Y25Q1:0.98 class=blue
bar gpu2 label="B200、次世代GPUの継続増強" start=Y25Q3:0.42 end=Y31:0.95 class="blue planned"
:::
::: lane dc label="データセンター\n拡張"
bar dc1 label="石狩データセンターの順次拡張\n（コンテナ型データセンターの構築）" start=Y25Q3:0.42 end=Y31:0.95 class="blue planned"
:::
:: graph gantt
