import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# --- 1. TASARIM VE AYARLAR ---
st.set_page_config(page_title="Borsa Analiz", layout="wide", page_icon="📈")

st.markdown("""
<style>
    .stApp {background-color: #f4f6f9;}
    .stat-card {background-color: white; padding: 15px; border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); border-top: 3px solid #3498db;}
    .news-card {background-color: #ffffff; border-left: 5px solid #e74c3c; padding: 15px; margin-top: 10px; border-radius: 5px;}
    .bullish {color: #27ae60; font-weight: bold;}
    .bearish {color: #c0392b; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

# --- 2. VARLIK HAVUZU ---
varlik_havuzu = {
    "🇹🇷 BIST (Borsa İstanbul)": [
        "THYAO (Türk Hava Yolları)", "ASELS (Aselsan)", "GARAN (Garanti BBVA)", "EREGL (Ereğli)",
        "SISE (Şişecam)", "BIMAS (BİM)", "AKBNK (Akbank)", "KCHOL (Koç Holding)", "SAHOL (Sabancı)",
        "TUPRS (Tüpraş)", "FROTO (Ford Otosan)", "SASA (Sasa Polyester)", "HEKTS (Hektaş)",
        "PETKM (Petkim)", "TCELL (Turkcell)", "YKBNK (Yapı Kredi)", "ISCTR (İş Bankası)",
        "ARCLK (Arçelik)", "VESTL (Vestel)", "TOASO (Tofaş)", "PGSUS (Pegasus)",
        "KONYA (Konya Çimento)", "EGEEN (Ege Endüstri)", "MIATK (Mia Teknoloji)",
        "ASTOR (Astor Enerji)", "EUPWR (Europower)", "KONTR (Kontrolmatik)", "SMRTG (Smart Güneş)",
        "GUBRF (Gübre Fab.)", "KOZAL (Koza Altın)", "ODAS (Odaş)", "ZOREN (Zorlu Enerji)"
    ],
    "🥇 Emtia & Madenler (TL/Dolar)": [
        "Gram Altın (TL)", "Çeyrek Altın (TL)", "Yarım Altın (TL)", "Tam Altın (TL)",
        "Ons Altın ($)", "Gümüş (Gram/TL)", "Gümüş (Ons/$)",
        "Brent Petrol ($)", "Bakır ($)", "Platin ($)"
    ],
    "₿ Kripto Paralar (Global)": [
        "BTC (Bitcoin)", "ETH (Ethereum)", "BNB (Binance Coin)", "XRP (Ripple)",
        "SOL (Solana)", "ADA (Cardano)", "DOGE (Dogecoin)", "AVAX (Avalanche)",
        "SHIB (Shiba Inu)", "DOT (Polkadot)", "MATIC (Polygon)", "LTC (Litecoin)"
    ],
    "🌎 Global Hisseler (ABD)": [
        "AAPL (Apple)", "MSFT (Microsoft)", "GOOGL (Google)", "AMZN (Amazon)",
        "TSLA (Tesla)", "NVDA (NVIDIA)", "META (Meta)", "NFLX (Netflix)",
        "AMD (Advanced Micro Devices)", "INTC (Intel)", "COIN (Coinbase)"
    ],
    "💱 Döviz Kurları": [
        "Dolar/TL", "Euro/TL", "Sterlin/TL", "Euro/Dolar"
    ]
}

# --- 3. AKILLI SEMBOL MOTORU ---
def sembol_cozucu(secim, manuel_giris, kategori):
    if manuel_giris:
        kod = manuel_giris.upper().strip()
        if "BIST" in kategori and ".IS" not in kod: return f"{kod}.IS", kod
        if "Kripto" in kategori and "-USD" not in kod: return f"{kod}-USD", kod
        return kod, kod
    
    isim = secim
    ozel_map = {
        "Gram Altın": "GRAM_ALTIN", "Çeyrek": "CEYREK_ALTIN",
        "Yarım": "YARIM_ALTIN", "Tam": "TAM_ALTIN",
        "Ons Altın": "GC=F", "Gümüş (Gram/TL)": "GUMUS_TL",
        "Gümüş (Ons/$)": "SI=F", "Brent Petrol": "BZ=F",
        "Dolar/TL": "TRY=X", "Euro/TL": "EURTRY=X",
        "Sterlin/TL": "GBPTRY=X", "Euro/Dolar": "EURUSD=X"
    }
    
    for k, v in ozel_map.items():
        if k in isim: return v, k
        
    if "(" in isim:
        kod = isim.split("(")[0].strip()
        if "BIST" in kategori: return f"{kod}.IS", kod
        if "Kripto" in kategori: return f"{kod}-USD", kod
        return kod, kod
        
    return "XU100.IS", "BIST100"

# --- 4. VERİ ÇEKME FONKSİYONU (CACHE + HATA KORUMALI) ---
@st.cache_data(ttl=300) # 5 Dakikalık önbellek (Hızlandırır)
def veri_getir(sembol, vade_gun):
    try:
        # TL Altın/Gümüş Hesaplama Modu
        ozel_hesaplar = ["GRAM_ALTIN", "CEYREK_ALTIN", "YARIM_ALTIN", "TAM_ALTIN", "GUMUS_TL"]
        
        # Dönem Ayarı (Veri eksik gelmesin diye biraz geniş tutuyoruz)
        periyot = "2y" 
        
        if sembol in ozel_hesaplar:
            ana_kod = "GC=F" if "ALTIN" in sembol else "SI=F"
            ons = yf.download(ana_kod, period=periyot, progress=False)
            usd = yf.download("TRY=X", period=periyot, progress=False)
            
            # MultiIndex Temizliği (Kritik Düzeltme)
            if isinstance(ons.columns, pd.MultiIndex): ons.columns = ons.columns.get_level_values(0)
            if isinstance(usd.columns, pd.MultiIndex): usd.columns = usd.columns.get_level_values(0)
            
            # Veri birleştirme
            df = pd.merge(ons['Close'], usd['Close'], left_index=True, right_index=True, suffixes=('_Ons', '_Usd'))
            
            # Formül
            gram_tl = (df['Close_Ons'] * df['Close_Usd']) / 31.1035
            
            if sembol == "GRAM_ALTIN": df['Close'] = gram_tl
            elif sembol == "CEYREK_ALTIN": df['Close'] = gram_tl * 1.63
            elif sembol == "YARIM_ALTIN": df['Close'] = gram_tl * 3.26
            elif sembol == "TAM_ALTIN": df['Close'] = gram_tl * 6.52
            elif sembol == "GUMUS_TL": df['Close'] = gram_tl
            
            df['Open'] = df['Close']
            df['High'] = df['Close']
            df['Low'] = df['Close']
            df.reset_index(inplace=True)
            
        else:
            # Standart Hisse
            df = yf.download(sembol, period=periyot, progress=False)
            if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
            df.reset_index(inplace=True)
        
        # Tarih Sütunu Garantisi (KeyError 'Date' Çözümü)
        if 'Date' not in df.columns:
            if 'Datetime' in df.columns: 
                df.rename(columns={'Datetime': 'Date'}, inplace=True)
            else:
                # Sütun yoksa index'i sütuna çevirmişizdir, ismini kontrol et
                df.rename(columns={df.columns[0]: 'Date'}, inplace=True)
            
        return df
    except Exception as e:
        return None

# --- 5. YAN MENÜ ---
with st.sidebar:
    st.title("🔍 Borsa Analiz")
    kategori_secim = st.selectbox("📂 Pazar Seçin:", list(varlik_havuzu.keys()))
    
    st.markdown("### 🔎 Hızlı Arama")
    manuel_arama = st.text_input("Kod Yaz (Örn: DOAS, SHIB):", help="Listede olmayan varlık kodu.")
    
    if not manuel_arama:
        varlik_secim = st.selectbox("📋 Veya Listeden Seçin:", varlik_havuzu[kategori_secim])
    else:
        varlik_secim = manuel_arama
        st.info(f"Aranan Kod: {manuel_arama.upper()}")
        
    st.markdown("---")
    zaman_araligi = st.radio("Grafik Aralığı:", ["1 Hafta", "1 Ay", "6 Ay", "1 Yıl", "Tümü"], index=2)
    zaman_map = {"1 Hafta": 7, "1 Ay": 30, "6 Ay": 180, "1 Yıl": 365, "Tümü": 730}
    gun_sayisi = zaman_map[zaman_araligi]
    
    st.markdown("---")
    if st.button("🔄 Analizi Yenile"):
        st.rerun()

# --- 6. ANA EKRAN ---
kod, isim = sembol_cozucu(varlik_secim, manuel_arama, kategori_secim)

st.title(f"📊 {isim} Finansal Raporu")

df_full = veri_getir(kod, gun_sayisi)

if df_full is not None and not df_full.empty:
    # Grafik verisini kes
    df_view = df_full.tail(gun_sayisi)
    
    # Metrikler
    son_fiyat = float(df_view['Close'].iloc[-1])
    onceki_fiyat = float(df_view['Close'].iloc[0])
    degisim = ((son_fiyat - onceki_fiyat) / onceki_fiyat) * 100
    
    # Yıllık Değişim
    try:
        yil_once = float(df_full['Close'].iloc[-365])
        yillik_degisim = ((son_fiyat - yil_once) / yil_once) * 100
    except:
        yillik_degisim = 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Anlık Fiyat", f"{son_fiyat:.2f}", f"%{degisim:.2f}")
    c2.metric("Dönem Zirve", f"{df_view['High'].max():.2f}")
    c3.metric("Dönem Dip", f"{df_view['Low'].min():.2f}")
    c4.metric("Yıllık Performans", f"%{yillik_degisim:.2f}")
    
    tab1, tab2, tab3 = st.tabs(["📈 Grafik", "📋 Veriler", "🤖 Yapay Zeka Yorumu"])
    
    with tab1:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df_view['Date'], y=df_view['Close'], name='Fiyat', line=dict(color='#2980b9', width=3)))
        
        # SMA50 (Sadece yeterli veri varsa)
        if len(df_view) > 50:
            df_view['SMA50'] = df_view['Close'].rolling(50).mean()
            fig.add_trace(go.Scatter(x=df_view['Date'], y=df_view['SMA50'], name='50 Günlük Ort.', line=dict(color='#f39c12', dash='dash')))
        
        fig.update_layout(template="plotly_white", height=500, title=f"{isim} Fiyat Grafiği", hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        
    with tab2:
        st.dataframe(df_view[['Date', 'Open', 'High', 'Low', 'Close']].sort_values(by='Date', ascending=False), use_container_width=True)

    with tab3:
        st.subheader("🤖 Algoritmik Piyasa Analizi")
        col_analiz, col_yorum = st.columns(2)
        
        with col_analiz:
            # RSI Hesapla
            delta = df_full['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            rsi_val = rsi.iloc[-1]
            
            st.write(f"**RSI Güç Endeksi:** {rsi_val:.2f}")
            if rsi_val > 70:
                st.markdown('<p class="bearish">⚠️ AŞIRI ALIM (Pahalı Bölge)</p>', unsafe_allow_html=True)
            elif rsi_val < 30:
                st.markdown('<p class="bullish">💎 AŞIRI SATIM (Ucuz Bölge)</p>', unsafe_allow_html=True)
            else:
                st.info("⚖️ Piyasa Dengeli")
                
            # Trend
            if 'SMA50' in df_view.columns:
                sma_son = df_view['SMA50'].iloc[-1]
                if not pd.isna(sma_son):
                    if son_fiyat > sma_son:
                        st.markdown(f'<p class="bullish">🚀 Yükseliş Trendi (Fiyat > Ortalama)</p>', unsafe_allow_html=True)
                    else:
                        st.markdown(f'<p class="bearish">🔻 Düşüş Eğilimi (Fiyat < Ortalama)</p>', unsafe_allow_html=True)

        with col_yorum:
            if degisim > 5:
                duygu = "Pozitif (Boğa)"
                mesaj = "Piyasa iştahlı. Hacimli alımlar var, yatırımcılar ralli havasında."
            elif degisim < -5:
                duygu = "Negatif (Ayı)"
                mesaj = "Satış baskısı hakim. Destek noktaları test ediliyor, riskten kaçış var."
            else:
                duygu = "Nötr / Bekle-Gör"
                mesaj = "Yatay seyir hakim. Piyasa yeni bir haber veya kırılım bekliyor."
            
            st.markdown(f"""
            <div class="news-card">
                <b>Genel Kanı:</b> {duygu}<br><br>
                <b>Simüle Edilmiş Yorum:</b> "{mesaj}"<br>
                <hr>
                <small><i>* Bu yorum teknik verilere dayalı yapay zeka çıkarımıdır.</i></small>
            </div>
            """, unsafe_allow_html=True)

else:
    st.error(f"⚠️ '{isim}' verisi alınamadı.")
    st.info("İnternet bağlantınızı kontrol edin veya geçerli bir kod girdiğinizden emin olun.")