# Fresnel Lens Generator (`~scripts`)

Blender (`bpy`) を使って、灯台用フレネルレンズ（半球を水平に輪切りにして底面に落とした同心円段付きレンズ）をパラメトリックに生成するスクリプト群です。  
ガラスの光学特性（屈折率・アッベ数・分散係数・Beer–Lambert 吸収色・製造精度ノイズ）は `glasses/*.yaml` で差し替えられます。

## ファイル構成

- `glasses/*.yaml`: ガラス・樹脂プリセット
  - `soda_lime_lighthouse.yaml`: 灯台フレネルレンズ向けの薄い青緑（$Fe^{2+}$ 吸収）ソーダライムガラス
  - `n_bk7.yaml`: 高純度ホウケイ酸クラウンガラス（無色・低分散）
  - `n_f2.yaml`: フリントガラス（中〜高分散）
  - `n_sf11.yaml`: 重フリントガラス（高屈折・強分散）
  - `pmma_acrylic.yaml`: 光学アクリル樹脂
  - `historical_handcast.yaml`: 気泡・脈理・表面うねりが大きめの歴史的鋳造ガラス
- `glass_config.py`: YAML 読込・Sellmeier / Cauchy 分散計算・Beer–Lambert 透過率計算（`bpy` 非依存）
- `fresnel_geometry.py`: フレネル輪帯プロファイルと閉多様体メッシュ生成（`bpy` 非依存）
- `generate_fresnel_lens.py`: メッシュ生成 CLI（`.glb` / `.gltf` / `.fbx` / `.blend` 出力）
- `render_previews.py`: プレビュー PNG 生成（レンズ画像は Cycles、色収差図は `numpy` の光線追跡）
- `lens_scene.py`: プレビュー用の Cycles シーン（照明・床・気泡）
- `verify_scripts.py`: プリセット整合性・分散計算・メッシュ閉多様体チェック（Blender 不要）

## 実行方法

スクリプトは PyPI の [`bpy`](https://pypi.org/project/bpy/)（Blender の Python モジュール版）で動くため、Blender 本体のインストールは不要です。  
初回は `bpy` のダウンロード（約 430 MB）が入ります。依存を変えたときは `uv lock --script <ファイル>` でロックを更新してください。

### フレネルレンズを生成

```bash
uv run ~scripts/generate_fresnel_lens.py -- \
  --glass ~scripts/glasses/soda_lime_lighthouse.yaml \
  --output Assets/dev.nikomaru.vrc/fresnel_soda_lime.glb \
  --radius 0.5 \
  --rings 6 \
  --segments 64
```

ガラスを差し替える場合は `--glass` を変更します。

```bash
uv run ~scripts/generate_fresnel_lens.py -- \
  --glass ~scripts/glasses/n_sf11.yaml \
  --output Assets/dev.nikomaru.vrc/fresnel_nsf11.glb
```

### プレビュー画像を生成

```bash
uv run ~scripts/render_previews.py --out-dir previews
```

### プリセット・幾何ロジックを検証

```bash
uv run --with pyyaml python ~scripts/verify_scripts.py
```

## YAML スキーマ概要

```yaml
id: soda_lime_lighthouse
name: Soda-Lime Glass (Lighthouse Fresnel)
category: soda-lime
description: ...

optical:
  n_d: 1.523                # ヘリウム d 線 (587.6 nm) での屈折率
  abbe_d: 60.0              # アッベ数 V_d
  cauchy:                   # sellmeier または cauchy を指定（省略時は n_d, V_d から近似）
    A: 1.5096
    B: 0.00462
    C: 0.0
  absorption_rgb_per_m: [3.2, 0.9, 1.0]  # Beer-Lambert 吸収係数 [1/m]
  base_tint_rgb: [0.91, 0.98, 0.97]      # 表面透過ベース色

quality_noise:
  surface_roughness: 0.025  # 研磨精度・微細傷
  waviness_amplitude: 0.0018 # 表面うねりの振幅
  waviness_scale: 18.0      # うねりの空間周波数
  striae_strength: 0.08     # 脈理（内部屈折率のゆらぎ）
  bubble_density: 0.02      # 気泡混入密度
  edge_bevel_m: 0.0015      # プリズムエッジの丸み [m]
  draft_angle_deg: 2.0      # 立ち上がり壁の抜き勾配 [deg]
```

## ライセンス

`bpy` を使う `generate_fresnel_lens.py`・`lens_scene.py`・`render_previews.py` は [GPL-3.0-or-later](LICENSE-GPL-3.0)、それ以外は [Apache-2.0](../LICENSE) です。
生成したメッシュと画像に GPL は適用されません。
