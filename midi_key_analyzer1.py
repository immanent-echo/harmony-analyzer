import streamlit as st
import music21 as m21
import os
import tempfile
import numpy as np
import matplotlib.pyplot as plt

# --- 1. ページ設定 (必ずコードの一番最初に書く) ---
# 修正箇所: ここでタイトルとレイアウトをまとめて設定します
st.set_page_config(
    page_title="MIDI/MusicXML 和声・調性分析",
    layout="wide"
)

# --- 2. スタイル・フォント設定 ---
# Matplotlibで日本語が文字化けしないように汎用フォントを指定
plt.rcParams['font.family'] = 'sans-serif'

# タイトル表示
st.title('🎹 和声学習支援：調性＆音域分析')
st.markdown("島岡譲「和声 理論と実習」に基づいた音域チェックと、`music21`による調性推定を行います。")

# --- 3. 定数定義（島岡和声の標準音域 MIDI Note Number） ---
RANGES = {
    "Soprano": (60, 81), # C4 - A5
    "Alto":    (55, 74), # G3 - D5
    "Tenor":   (48, 67), # C3 - G4
    "Bass":    (41, 60)  # F2 - C4 (実習の基本範囲)
}

# --- 4. ファイルアップロード ---
uploaded_file = st.file_uploader(
    "MIDI (.mid) または MusicXML (.xml, .mxl) ファイルをアップロードしてください", 
    type=["mid", "midi", "xml", "musicxml", "mxl"]
)

if uploaded_file is not None:
    # ファイル内容の読み込み
    file_data = uploaded_file.getvalue()
    original_extension = uploaded_file.name.split('.')[-1]
    file_path = None
    
    try:
        # 一時ファイルを作成して保存（music21に読み込ませるため）
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{original_extension}") as tmp_file:
            tmp_file.write(file_data)
            file_path = tmp_file.name

        with st.spinner('ファイルを解析中...'):
            # music21でファイルをパース
            score = m21.converter.parse(file_path)

            # --- A. 調性判定 ---
            overall_key = score.analyze('key')
            key_name = f"{overall_key.tonic.name} {overall_key.mode}"
            
            # --- B. 音域分布データの作成 (numpy使用) ---
            pitches = []
            # flat.notes で全ての音符・和音を取得
            for element in score.flatten().notes: # .flat は非推奨のため .flatten() を使用推奨ですが、動かない場合は .flat に戻してください
                if element.isNote:
                    pitches.append(element.pitch.midi)
                elif element.isChord:
                    for p in element.pitches:
                        pitches.append(p.midi)
            
            # numpy配列に変換
            np_pitches = np.array(pitches)

        # --- 結果表示エリア ---
        st.subheader('✅ 解析結果')
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric(label="推定された調性", value=key_name)
        with col2:
            st.metric(label="総ノート数", value=len(np_pitches))

        st.divider()

        # --- C. ヒストグラムと音域の可視化 ---
        if len(np_pitches) > 0:
            st.subheader('📊 音域分布ヒストグラム（島岡和声準拠）')
            st.markdown("背景色は各声部の標準音域を示しています。")

            # グラフの描画
            fig, ax = plt.subplots(figsize=(10, 6))
            
            # 1. ヒストグラム (binは1音単位)
            min_pitch = max(0, np_pitches.min() - 5)
            max_pitch = min(127, np_pitches.max() + 5)
            bins = np.arange(min_pitch, max_pitch + 1)
            
            n, bins, patches = ax.hist(np_pitches, bins=bins, color='#333333', alpha=0.7, label='Note Count', rwidth=0.8)

            # 2. 島岡和声の音域を背景色として描画
            # (S=赤系, A=黄系, T=緑系, B=青系)
            ranges_settings = [
                ("Soprano (C4-A5)", RANGES["Soprano"], 'red', 0.1, 0.8),
                ("Alto (G3-D5)",    RANGES["Alto"],    'orange', 0.1, 0.6),
                ("Tenor (C3-G4)",   RANGES["Tenor"],   'green', 0.1, 0.4),
                ("Bass (F2-C4)",    RANGES["Bass"],    'blue', 0.1, 0.2)
            ]

            # Y軸の最大値を取得（ラベル位置調整用）
            y_max = ax.get_ylim()[1]

            for label, (low, high), color, alpha, label_pos_ratio in ranges_settings:
                # 音域の帯を描画
                ax.axvspan(low, high, color=color, alpha=alpha, label=label)
                # 音域ラベルを表示
                ax.text(low, y_max * label_pos_ratio, label, color=color, fontweight='bold', fontsize=9)

            # 3. グラフの体裁整理
            ax.set_xlabel('MIDI Note Number (Middle C = 60)')
            ax.set_ylabel('Count')
            ax.set_title('Pitch Distribution & Standard Vocal Ranges')
            ax.grid(axis='y', linestyle='--', alpha=0.5)
            
            # X軸を音名表記にする（オクターブごと）
            tick_locs = np.arange(min_pitch, max_pitch, 12) 
            ax.set_xticks(tick_locs)
            tick_labels = [m21.pitch.Pitch(midi=int(x)).nameWithOctave for x in tick_locs]
            ax.set_xticklabels(tick_labels)

            # Streamlitにグラフを表示
            st.pyplot(fig)

            # --- D. 音域内包率の計算 ---
            # 全声部合算範囲（F2=41 から A5=81）
            total_min = 41
            total_max = 81
            
            in_range_count = np.sum((np_pitches >= total_min) & (np_pitches <= total_max))
            percentage = (in_range_count / len(np_pitches)) * 100
            
            st.caption(f"**四声体標準音域（F2〜A5）への収束率:** {percentage:.1f}%")
            if percentage < 100:
                st.warning(f"注意: 全体の {100-percentage:.1f}% の音が、島岡和声の標準的な四声体音域(F2-A5)の外にあります。ピアノ曲などの場合は正常ですが、厳格な和声課題の場合は確認してください。")

        else:
            st.warning("ノート情報が見つかりませんでした。")

    except m21.converter.ConverterException:
        st.error("エラー: ファイルを読み込めませんでした。正しいMIDIまたはXMLファイルか確認してください。")
    except Exception as e:
        st.error(f"予期せぬエラーが発生しました: {e}")
    
    finally:
        # 一時ファイルの削除（サーバーのゴミ掃除）
        if file_path and os.path.exists(file_path):
            os.remove(file_path)