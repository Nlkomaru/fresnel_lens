#import "template.typ": *
#import "@preview/colorful-boxes:1.2.0": *
#import "@preview/codelst:2.0.2": sourcecode

#show: project.with(
  title: "Fresnel Lens Shader & Optical Glass Notes",
  authors: (
    (
      name: "Nikomaru",
      email: "nikomaru@nikomaru.dev",
      affiliation: "Nikomaru",
    ),
  ),
  date: datetime.today().display("[month repr:short] [day], [year]"),
)

#set text(size: 10.5pt)
#set heading(numbering: "1.")
#set enum(numbering: "1.a.i)")
#show heading: set block(below: 1em, above: 1.5em)
#show figure: set block(below: 2em, above: 4em)

= 概要

本ドキュメントは、灯台用フレネルレンズ（ブルズアイ・閃光レンズ）をはじめとするガラス依存の 3D 作品を Blender / Unity (VRChat) 上で再現するための光学特性調査ノートである。
ガラス種別を YAML プリセットで差し替えられるように、以下の 4 軸でパラメータを整理する。

+ *屈折・分散*: 屈折率 $n_d$、アッベ数 $V_d$、Sellmeier / Cauchy 分散式
+ *反射*: スネルの法則およびフレネル方程式（Schlick 近似）
+ *吸収（着色）*: Beer–Lambert 則による厚み依存の透過色（ソーダライムガラスの $"Fe"^(2+)$ 由来の青緑色など）
+ *品質・製造ノイズ*: 表面うねり（waviness）、マイクロラフネス、脈理（striae / 屈折率ゆらぎ）、気泡（bubbles）、エッジの丸み（bevel）および金型抜き勾配（draft angle）

= 屈折率・アッベ数・波長分散

== フラウンホーファー線

光学ガラスの屈折率と分散は、以下の標準波長（フラウンホーファー線）で定義される @schott_optical_glass @refractiveindex_info。

#figure(
  table(
    columns: 4,
    inset: 6pt,
    align: (center, center, center, left),
    [*線記号*], [*波長 $lambda$ [nm]*], [*対応要素*], [*備考*],
    [$F$], [486.13], [水素 (青)], [短波長側の分散基準],
    [$d$], [587.56], [ヘリウム (黄)], [代表的な基準屈折率 $n_d$],
    [$e$], [546.07], [水銀 (緑)], [JIS / 欧州系で併用される $n_e$],
    [$C$], [656.27], [水素 (赤)], [長波長側の分散基準],
  ),
  caption: [光学ガラス評価に用いる主要フラウンホーファー線],
)

== アッベ数（Abbe Number）

アッベ数 $V_d$ は、基準屈折率に対する分散（色収差の強さ）の逆数を表す無次元量である。

$ V_d = (n_d - 1) / (n_F - n_C) $

- *$V_d > 55$（クラウンガラス系）*: 低分散。色のにじみ（虹色フリンジ）は穏やか。
- *$V_d < 50$（フリントガラス系）*: 高分散。フレネルレンズのプリズム角で強い分光（ファイア）が生じる。

リアルタイムシェーダー（GrabPass 等）では、R/G/B の 3 波長（目安として $lambda_R = 656.3$ nm, $lambda_G = 587.6$ nm, $lambda_B = 486.1$ nm）ごとに屈折率 $(n_R, n_G, n_B)$ を評価して 3 回サンプリングすることで色分散を近似できる。

== 分散式（Sellmeier 式と Cauchy 式）

波長 $lambda$ [μm] に対する屈折率 $n(lambda)$ の算出には、精度の高い *Sellmeier 式* と軽量な *Cauchy 式* を使い分ける。

*Sellmeier 式（3項型・SCHOTT ガラスカタログ標準）*:

$ n^2(lambda) - 1 = (B_1 lambda^2) / (lambda^2 - C_1) + (B_2 lambda^2) / (lambda^2 - C_2) + (B_3 lambda^2) / (lambda^2 - C_3) $

*Cauchy 式（近似・シェーダー実装向け）*:

$ n(lambda) = A + B / lambda^2 + C / lambda^4 $

YAML プリセットでは `sellmeier` 係数または `cauchy` 係数のどちらかを保持し、存在しない場合は $n_d$ と $V_d$ から最小限の 2 項 Cauchy 近似を導出できるようにする。

$ B = (n_F - n_C) / (1 / lambda_F^2 - 1 / lambda_C^2), quad A = n_d - B / lambda_d^2 $

= 代表的なガラス・樹脂プリセット比較

#figure(
  table(
    columns: 6,
    inset: 6pt,
    align: (left, center, center, left, left, left),
    [*プリセット ID*], [*$n_d$*], [*$V_d$*], [*分類*], [*色味・吸収*], [*主な用途*],
    [`soda_lime_lighthouse`], [1.523], [60.0], [ソーダライム], [薄い青緑 ($"Fe"^(2+)$ 吸収)], [灯台用フレネルレンズ],
    [`n_bk7`], [1.5168], [64.17], [ホウケイ酸クラウン], [無色透明（高透過）], [精密光学レンズ],
    [`n_f2`], [1.6201], [36.43], [フリント], [ほぼ無色・中〜高分散], [プリズム・分光作品],
    [`n_sf11`], [1.7847], [25.68], [重フリント], [微黄・高屈折・強分散], [強い虹色分散の演出],
    [`pmma_acrylic`], [1.4906], [53.2], [アクリル樹脂], [無色・軽量], [現代の薄型フレネルレンズ],
    [`historical_handcast`], [1.525], [58.0], [鋳造ソーダライム], [濃い青緑＋気泡・脈理], [ヴィンテージ灯台・古ガラス],
  ),
  caption: [YAML プリセットで扱うガラス・樹脂の光学定数一覧 @schott_optical_glass @refractiveindex_info @rubin1985sodalime],
)

= 反射と厚み依存の吸収

== フレネル反射（Schlick 近似）

空気 ($n_1 = 1.0$) からガラス ($n_2 = n_d$) への垂直入射反射率 $F_0$ および入射角 $theta$ における反射率 $F(theta)$ は以下で近似できる。

$ F_0 = ((n_1 - n_2) / (n_1 + n_2))^2, quad F(theta) = F_0 + (1 - F_0) (1 - cos theta)^5 $

ソーダライムガラス ($n_d = 1.523$) では $F_0 approx 0.043$（約 4.3%）、重フリントガラス ($n_d = 1.785$) では $F_0 approx 0.079$（約 7.9%）となり、重ガラスほど表面反射が強く硬質な印象になる。

== Beer–Lambert 則による青緑着色

灯台用の厚いソーダライムガラスが切断面や段差の縁で青緑色（エメラルド〜ブルーグリーン）に見えるのは、原料中の鉄分（主に第一鉄イオン $"Fe"^(2+)$）が赤〜近赤外域を吸収し、青〜緑域を相対的に多く透過するためである @rubin1985sodalime。

光路長（ガラス厚み）$d$ [m] とスペクトル吸収係数 $alpha_c$ [$"m"^(-1)$] に対する透過率 $T_c$ は Beer–Lambert 則で表される。

$ T_c(d) = exp(-alpha_c d) quad (c in \{R, G, B\}) $

- *薄い部分* ($d = 5$ mm): ほぼ無色透明に見える。
- *厚い部分・エッジ* ($d = 50$ mm 以上): $alpha_R > alpha_G, alpha_B$ のため赤が削られ、青緑色が強く現れる。

シェーダー側では Depth / 厚みバッファ、あるいは背面パスとの距離から $d$ を推定し、Blender 側では `Volume Absorption`（または `Principled BSDF` の `Absorption` 相当）で再現する。

= 製造・生成精度による品質ノイズ

理想的な光学面だけでなく、実物の灯台レンズや歴史的ガラス作品らしさを出すため、品質ノイズを以下のパラメータ群でモデル化する。

#figure(
  table(
    columns: 4,
    inset: 6pt,
    align: (left, left, left, left),
    [*パラメータ*], [*物理的起源*], [*視覚的影響*], [*再現先*],
    [`surface_roughness`], [研磨精度・微細傷], [透過像のぼやけ、ハイライトの広がり], [Shader Roughness / BSDF],
    [`waviness_amplitude`], [鋳造・研磨時の表面うねり], [反射像・集光パターンのゆるやかな歪み], [Normal / Bump Noise],
    [`waviness_scale`], [うねりの空間周波数], [大きな歪みか細かな揺らぎか], [Noise Scale],
    [`striae_strength`], [脈理（内部の屈折率不均一）], [局所的な $n$ の揺らぎによる筋状の歪み], [IOR Map / 3D Noise],
    [`bubble_density`], [溶融時の気泡混入], [内部の点状ハイライト・散乱], [Volume / Scatter / Tex],
    [`edge_bevel_m`], [プリズム先端の欠け・丸み], [理論エッジのハイライト太り・迷光], [Mesh / Profile 生成],
    [`draft_angle_deg`], [金型からの抜き勾配], [立ち上がり壁のわずかな傾斜（非垂直化）], [Mesh / Profile 生成],
  ),
  caption: [ガラス製造精度・経年劣化に由来する品質ノイズ項目],
)

= フレネルレンズ形状生成の設計方針

`Fresnel_lens2.glb` のように半球（球面レンズ）を水平にスライスして各輪帯を基盤面まで落とす形状は、以下の手順でパラメトリックに生成できる。

+ *光学設計*: レンズ半径 $R$、目標焦点距離 $f$、ガラス屈折率 $n_d$ から薄肉レンズ／単面球面の曲率半径 $R_c$ を決める（直接 `curvature_radius` を指定することも可）。
  $ R_c = f (n_d - 1) $
+ *輪帯スライス*: 中心から外周に向けて $N$ 個の輪帯（中央の bull's-eye 凸部＋同心円プリズム）に分割する。分割方式は等ステップ高（`equal_height`: 球面を水平に等間隔で輪切り）を既定とする。
+ *立ち上がり壁と抜き勾配*: 各輪帯の段差壁に `draft_angle_deg` を与えて実物らしいプリズム断面にし、底面 `z = 0` に閉じたマニホールドな回転体（Revolution Mesh）として構築する。
+ *ガラスマテリアルの差し替え*: `~scripts/glasses/*.yaml` を指定して、`IOR`、`Dispersion`（対応 Blender バージョン）、`Roughness`、`Absorption`、および品質ノイズ用の Procedural Bump を自動構築する。

= 今後の展開（VRChat / Unity シェーダー）

+ 本ノートの YAML プリセットから Unity Material / HLSL 定数（`n_R, n_G, n_B`, `F_0`, `absorption_rgb`）を生成するエクスポーターを追加する。
+ VRChat 向けに `GrabPass`（または単一パス近似）を用いた 3 波長屈折・色分散＋Beer–Lambert 厚み吸収シェーダーを実装する。
+ 灯台フレーム（真鍮・黒塗装の十字リブ）と組み合わせて、壁面のコースティクス（集光パターン）をベイク／擬似投影できるようにする。

#bibliography("works.bib", style: "style.csl")
