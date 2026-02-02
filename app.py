import streamlit as st
from google import genai
from google.genai import types
import docx
import json
import re

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(page_title="Quiz Interactif", page_icon="🎮", layout="centered")

# --- STYLE CSS (Boutons et Design) ---
st.markdown("""
<style>
    .stButton button {
        width: 100%;
        border-radius: 12px;
        height: 3.5em;
        font-weight: 600;
        border: 2px solid #f0f2f6;
        transition: all 0.3s;
    }
    .stButton button:hover {
        border-color: #ff4b4b;
        color: #ff4b4b;
    }
    .question-card {
        background-color: #f9f9f9;
        padding: 20px;
        border-radius: 15px;
        margin-bottom: 20px;
        border-left: 5px solid #ff4b4b;
    }
</style>
""", unsafe_allow_html=True)

# --- GESTION DE LA MÉMOIRE (SESSION) ---
if 'quiz_data' not in st.session_state:
    st.session_state['quiz_data'] = None
if 'user_answers' not in st.session_state:
    st.session_state['user_answers'] = {}
if 'score' not in st.session_state:
    st.session_state['score'] = 0

# --- FONCTIONS LOGIQUES ---
def reset_quiz():
    st.session_state['quiz_data'] = None
    st.session_state['user_answers'] = {}
    st.session_state['score'] = 0

def set_answer(question_index, answer_label, correct_option):
    is_correct = (answer_label == correct_option)
    st.session_state['user_answers'][question_index] = {
        'selected': answer_label,
        'is_correct': is_correct
    }
    if is_correct:
        st.session_state['score'] += 1

# --- BARRE LATÉRALE ---
with st.sidebar:
    st.header("⚙️ Paramètres")
    
    # Récupération clé API
    try:
        default_key = st.secrets["GOOGLE_API_KEY"]
    except:
        default_key = ""
    api_key = st.text_input("Clé API Google :", value=default_key, type="password")
    
    # Choix du modèle (basé sur votre liste qui marchait)
    model_name = st.selectbox(
        "Modèle IA :", 
        ["gemini-2.0-flash", "gemini-flash-latest"],
        index=0
    )

    if st.button("🗑️ Recommencer à zéro"):
        reset_quiz()
        st.rerun()

    # Affichage du score en temps réel
    if st.session_state['quiz_data']:
        current_score = st.session_state['score']
        total_q = len(st.session_state['quiz_data'])
        st.divider()
        st.metric("Score Actuel", f"{current_score} / {total_q}")
        st.progress(current_score / total_q)

# --- GÉNÉRATION DU QUIZ (IA) ---
def generate_quiz_json(client, content_part):
    prompt = """
    Agis comme un développeur d'application éducative.
    Analyse ce cours et génère 10 questions à choix multiples (QCM) pour un enfant.
    
    RÈGLE ABSOLUE : Réponds UNIQUEMENT avec du JSON brut. Pas de texte avant, pas de markdown (```json).
    Structure obligatoire :
    [
        {
            "question": "L'énoncé de la question ?",
            "options": ["Choix A", "Choix B", "Choix C"],
            "correct_answer": "Le texte exact du bon choix",
            "explanation": "Pourquoi c'est la bonne réponse (phrase courte et pédagogique)."
        }
    ]
    """
    
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=[content_part, prompt] # On envoie le fichier + le prompt
        )
        
        # Nettoyage de la réponse (au cas où l'IA bavarde)
        txt = response.text
        # On enlève les balises markdown si présentes
        txt = txt.replace("```json", "").replace("```", "").strip()
        # On cherche le début du JSON '[' et la fin ']'
        start = txt.find('[')
        end = txt.rfind(']') + 1
        if start != -1 and end != -1:
            json_str = txt[start:end]
            return json.loads(json_str)
        else:
            st.error("L'IA n'a pas renvoyé de JSON valide. Réessayez.")
            return None
            
    except Exception as e:
        st.error(f"Erreur IA : {e}")
        return None

# --- INTERFACE PRINCIPALE ---
st.title("🎓 Quiz Interactif")

if not api_key:
    st.warning("👈 Veuillez entrer votre clé API dans le menu de gauche.")
    st.stop()

# Connexion API
try:
    client = genai.Client(api_key=api_key)
except:
    pass

# ÉCRAN 1 : UPLOAD
if st.session_state['quiz_data'] is None:
    st.info("Dépose ton cours (PDF, Photo ou Word) pour lancer le jeu !")
    
    uploaded_file = st.file_uploader("", type=['pdf', 'docx', 'txt', 'png', 'jpg', 'jpeg'])
    
    if st.button("🚀 GÉNÉRER LE QUIZ", type="primary", use_container_width=True):
        if uploaded_file:
            with st.spinner("L'IA lit le cours et prépare les questions..."):
                content_part = None
                
                # --- C'EST ICI QUE J'AI CORRIGÉ L'ERREUR ---
                try:
                    # CAS 1 : PDF
                    if uploaded_file.name.endswith('.pdf'):
                        content_part = types.Part.from_bytes(
                            data=uploaded_file.getvalue(),
                            mime_type="application/pdf"
                        )
                    
                    # CAS 2 : IMAGES (Photos de cahier)
                    elif uploaded_file.name.endswith(('.png', '.jpg', '.jpeg')):
                        content_part = types.Part.from_bytes(
                            data=uploaded_file.getvalue(),
                            mime_type=uploaded_file.type
                        )
                        
                    # CAS 3 : WORD (Extraction texte)
                    elif uploaded_file.name.endswith('.docx'):
                        doc = docx.Document(uploaded_file)
                        text_content = "\n".join([p.text for p in doc.paragraphs])
                        content_part = text_content # Pour du texte simple, on envoie la string direct
                    
                    # CAS 4 : TEXTE BRUT
                    else:
                        text_content = str(uploaded_file.read(), "utf-8")
                        content_part = text_content

                    # APPEL DE LA FONCTION
                    quiz_data = generate_quiz_json(client, content_part)
                    
                    if quiz_data:
                        st.session_state['quiz_data'] = quiz_data
                        st.rerun()
                        
                except Exception as e:
                    st.error(f"Erreur technique lors de la lecture : {e}")
        else:
            st.warning("N'oublie pas de déposer un fichier !")

# ÉCRAN 2 : LE JEU
else:
    quiz = st.session_state['quiz_data']
    
    # Barre de progression globale
    progression = len(st.session_state['user_answers']) / len(quiz)
    st.progress(progression)
    
    for i, q in enumerate(quiz):
        # On affiche la question dans une jolie carte
        st.markdown(f"""<div class="question-card"><h3>Question {i+1}</h3><p style="font-size:1.2em; color:#333;">{q['question']}</p></div>""", unsafe_allow_html=True)
        
        user_resp = st.session_state['user_answers'].get(i)
        
        # --- CAS A : PAS ENCORE RÉPONDU ---
        if user_resp is None:
            cols = st.columns(len(q['options']))
            for idx, option in enumerate(q['options']):
                # Bouton interactif
                if cols[idx].button(option, key=f"q{i}_opt{idx}"):
                    set_answer(i, option, q['correct_answer'])
                    st.rerun() # On recharge pour afficher le résultat
        
        # --- CAS B : DÉJÀ RÉPONDU ---
        else:
            if user_resp['is_correct']:
                st.success(f"✅ Bravo ! Tu as choisi : **{user_resp['selected']}**")
            else:
                st.error(f"❌ Dommage... Tu as choisi : **{user_resp['selected']}**")
                st.markdown(f"👉 La bonne réponse était : **{q['correct_answer']}**")
            
            # Explication pédagogique
            st.info(f"💡 **Le savais-tu ?** {q['explanation']}")
        
        st.write("---") # Séparateur

    # FIN DU JEU
    if len(st.session_state['user_answers']) == len(quiz):
        score = st.session_state['score']
        total = len(quiz)
        
        st.markdown(f"<h2 style='text-align: center;'>Score Final : {score} / {total}</h2>", unsafe_allow_html=True)
        
        if score == total:
            st.balloons()
            st.markdown("<h3 style='text-align: center; color: green;'>🥇 EXCELLENT TRAVAIL !</h3>", unsafe_allow_html=True)
        elif score > total / 2:
            st.markdown("<h3 style='text-align: center; color: orange;'>👏 Bien joué !</h3>", unsafe_allow_html=True)
        
        if st.button("🔄 Faire un nouveau Quiz", type="primary", use_container_width=True):
            reset_quiz()
            st.rerun()