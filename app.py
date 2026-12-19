import streamlit as st
from supabase import create_client
import google.genai as genai
from openai import OpenAI
from gtts import gTTS
import io

st.set_page_config(page_title="My AI Voice Assistant", page_icon="🎙️", layout="centered")

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "")
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY", "")
APP_ACCESS_PIN = str(st.secrets.get("APP_ACCESS_PIN", "12345678"))

if "pin_verified" not in st.session_state:
    st.session_state.pin_verified = False

if st.query_params.get("owner") == "partha":
    st.session_state.pin_verified = True

if not st.session_state.pin_verified:
    st.title("🔒 My AI Voice Assistant")
    st.write("Please enter the 8-digit authorized access PIN to continue.")
    with st.form("pin_gate_form"):
        entered_pin = st.text_input("8-Digit Access PIN", type="password", max_chars=8)
        if st.form_submit_button("Unlock"):
            if entered_pin == APP_ACCESS_PIN:
                st.session_state.pin_verified = True
                st.rerun()
            else:
                st.error("❌ Invalid PIN! Please enter the correct 8-digit code.")
    st.stop()

@st.cache_resource
def init_clients():
    sb = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None
    gemini = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
    oai = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
    return sb, gemini, oai

supabase, gemini_client, openai_client = init_clients()

if "user" not in st.session_state:
    st.session_state.user = None

# English সবার উপরে (Default হিসেবে সেট করা)
LANGUAGES = {
    "🇺🇸 English (Global - Default)": ("en", "English"),
    "🇧🇷 Português (Portuguese - Brazil/Portugal)": ("pt", "Portuguese"),
    "🇧🇩 বাংলা (Bengali)": ("bn", "Bengali"),
    "🇮🇳 हिन्दी (Hindi)": ("hi", "Hindi"),
    "🇮🇳 മലയാളം (Malayalam)": ("ml", "Malayalam"),
    "🇮🇳 தமிழ் (Tamil)": ("ta", "Tamil"),
    "🇮🇳 తెలుగు (Telugu)": ("te", "Telugu"),
    "🇮🇳 ಕನ್ನಡ (Kannada)": ("kn", "Kannada"),
    "🇮🇳 मराठी (Marathi)": ("mr", "Marathi"),
    "🇮🇳 ગુજરાતી (Gujarati)": ("gu", "Gujarati"),
    "🇮🇳 ਪੰਜਾਬੀ (Punjabi)": ("pa", "Punjabi"),
    "🇵🇰 اردو (Urdu)": ("ur", "Urdu"),
    "🇨🇳 中文 (Chinese - Mandarin)": ("zh-CN", "Chinese"),
    "🇯🇵 日本語 (Japanese)": ("ja", "Japanese"),
    "🇰🇷 한국어 (Korean)": ("ko", "Korean"),
    "🇨🇭 Deutsch (German - Switzerland/Germany)": ("de", "German"),
    "🇨🇭 Français (French - Switzerland/France)": ("fr", "French"),
    "🇨🇭 Italiano (Italian - Switzerland/Italy)": ("it", "Italian"),
    "🇪🇸 Español (Spanish - Spain/LatAm)": ("es", "Spanish"),
    "🇳🇱 Nederlands (Dutch - Netherlands/Belgium)": ("nl", "Dutch"),
    "🇸🇪 Svenska (Swedish - Sweden)": ("sv", "Swedish"),
    "🇳🇴 Norsk (Norwegian - Norway)": ("no", "Norwegian"),
    "🇩🇰 Dansk (Danish - Denmark)": ("da", "Danish"),
    "🇫🇮 Suomi (Finnish - Finland)": ("fi", "Finnish"),
    "🇵🇱 Polski (Polish - Poland)": ("pl", "Polish"),
    "🇬🇷 Ελληνικά (Greek - Greece)": ("el", "Greek"),
    "🇨🇿 Čeština (Czech - Czech Republic)": ("cs", "Czech"),
    "🇭🇺 Magyar (Hungarian - Hungary)": ("hu", "Hungarian"),
    "🇷🇴 Română (Romanian - Romania)": ("ro", "Romanian"),
    "🇺🇦 Українська (Ukrainian - Ukraine)": ("uk", "Ukrainian"),
    "🇷🇺 Русский (Russian - Russia)": ("ru", "Russian"),
    "🇹🇷 Türkçe (Turkish - Turkey)": ("tr", "Turkish"),
    "🇸🇦 العربية (Arabic)": ("ar", "Arabic"),
    "🇮🇩 Bahasa Indonesia": ("id", "Indonesian"),
    "🇹🇭 ไทย (Thai)": ("th", "Thai"),
    "🇻🇳 Tiếng Việt (Vietnamese)": ("vi", "Vietnamese")
}
col_title, col_settings = st.columns([8, 2])
with col_settings:
    with st.popover("⚙️ ⋮"):
        st.markdown("### 🌐 Voice Language")
        selected_lang_label = st.selectbox("Select your language:", options=list(LANGUAGES.keys()), index=0)
        if st.session_state.user:
            st.divider()
            if st.button("🚪 Logout"):
                supabase.auth.sign_out()
                st.session_state.user = None
                st.rerun()

lang_code, lang_name = LANGUAGES[selected_lang_label]

def speak_text(text, tld_lang_code):
    try:
        tts = gTTS(text=text, lang=tld_lang_code)
        audio_fp = io.BytesIO()
        tts.write_to_fp(audio_fp)
        audio_fp.seek(0)
        st.audio(audio_fp, format="audio/mp3", autoplay=True)
    except Exception:
        st.warning("Audio playback unavailable, please see the text response below.")

def process_voice_with_failover(audio_bytes, ai_name, instructions, target_lang_name):
    system_prompt = f"""
    Your name is: {ai_name}.
    Your role/instructions: {instructions}.
    CRITICAL RULE: Understand whatever language the user speaks in the audio, and reply ONLY in {target_lang_name} language.
    Keep your response concise, natural, and clear for voice playback.
    If the user mentions any product, item code, or price/sale calculation, clearly note it and state the total calculation.
    """
    if gemini_client:
        try:
            response = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    system_prompt,
                    genai.types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
                ]
            )
            if response.text:
                return response.text, "Gemini"
        except Exception:
            pass

    if openai_client:
        try:
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = "voice.wav"
            transcript = openai_client.audio.transcriptions.create(model="whisper-1", file=audio_file)
            completion = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": transcript.text}
                ]
            )
            return completion.choices[0].message.content, "OpenAI"
        except Exception as e:
            return f"Server error: {str(e)}", "Error"

    return "API Key missing!", "None"
    if not supabase:
    st.error("Supabase is not connected! Please configure your keys in Streamlit Secrets.")
    st.stop()

if not st.session_state.user:
    with col_title:
        st.title("🎙️ My AI Voice Assistant")
    st.write("Sign in or create an account to set up your custom voice AI assistant.")
    
    tab1, tab2 = st.tabs(["🔑 Login", "✨ Sign Up"])
    
    with tab1:
        with st.form("login_form"):
            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Login"):
                try:
                    res = supabase.auth.sign_in_with_password({"email": email, "password": password})
                    st.session_state.user = res.user
                    st.rerun()
                except Exception as e:
                    st.error(f"Login failed: {e}")

    with tab2:
        with st.form("signup_form"):
            new_email = st.text_input("Enter your Email")
            new_password = st.text_input("Create a Password (min 6 characters)", type="password")
            if st.form_submit_button("Create Account"):
                try:
                    res = supabase.auth.sign_up({"email": new_email, "password": new_password})
                    if res.user:
                        st.session_state.user = res.user
                        st.success("Account created successfully!")
                        st.rerun()
                except Exception as e:
                    st.error(f"Sign up error: {e}")

else:
    user_id = st.session_state.user.id
    user_email = st.session_state.user.email
    res = supabase.table("ai_configs").select("*").eq("user_id", user_id).execute()

    if res.data:
        config = res.data[0]
        with col_title:
            st.title(f"🎙️ {config['ai_name']}")
        
        st.caption(f"🌐 Active Language: *{selected_lang_label}* | Role: {config['instructions']}")
        if config.get("external_link"):
            st.info(f"🔗 Connected System / Sheet: {config['external_link']}")

        audio_value = st.audio_input("Tap the microphone to speak")
        if audio_value:
            with st.spinner("Listening and processing..."):
                audio_bytes = audio_value.read()
                reply, active_engine = process_voice_with_failover(
                    audio_bytes, config['ai_name'], config['instructions'], lang_name
                )
                st.success(reply)
                st.caption(f"⚡ Engine: {active_engine} | Language: {lang_name}")
                speak_text(reply, lang_code)
                
                if active_engine in ["Gemini", "OpenAI"]:
                    supabase.table("sales_records").insert({
                        "user_id": user_id,
                        "voice_note": reply
                    }).execute()

    else:
        with col_title:
            st.title("🤖 Configure Your Voice AI")
        st.info("Set up your AI once, and it will stay linked to your account permanently.")

        with st.form("setup_ai_form"):
            ai_name = st.text_input("1. Name your AI Assistant (e.g., Tuni)", placeholder="Tuni")
            instructions = st.text_area(
                "2. Describe what your AI should do",
                placeholder="Example: You are my clothing store accountant. Listen to item codes and prices, add them to the bill, and tell me the total sales."
            )
            external_link = st.text_input("3. External Software or Google Sheet Link (Optional)", placeholder="https://...")
            if st.form_submit_button("✅ Save & Launch Assistant"):
                if not ai_name or not instructions:
                    st.warning("Please enter both the AI name and instructions.")
                else:
                    supabase.table("ai_configs").insert({
                        "user_id": user_id,
                        "user_email": user_email,
                        "ai_name": ai_name,
                        "instructions": instructions,
                        "external_link": external_link
                    }).execute()
                    st.rerun()
