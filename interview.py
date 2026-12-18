import asyncio
import edge_tts
from pathlib import Path
import sys
import re
from pydub import AudioSegment

# ────────────────────────────────────────────────
# Voices
# ────────────────────────────────────────────────
VOICE_EXPERT   = "fr-FR-HenriNeural"   # Expert 1
VOICE_EXPERT2  = "fr-FR-RemyMultilingualNeural"     # ← Expert 2 (plus stable)
VOICE_INTERVIEWER = "fr-FR-DeniseNeural"
INTRO_VOICE    = "fr-FR-HenriNeural"

# Rates / Pitch / Volume
RATE_EXPERT    = "-4%"
RATE_EXPERT2   = "-6%"
RATE_INTERVIEWER = "-2%"
RATE_INTRO_OUTRO = "-8%"

PITCH_EXPERT   = "+1Hz"
PITCH_EXPERT2  = "+0Hz"
PITCH_INTERVIEWER = "+2Hz"
PITCH_INTRO_OUTRO = "+1Hz"

VOLUME_EXPERT  = "+20%"
VOLUME_EXPERT2 = "+19%"
VOLUME_INTERVIEWER = "+18%"
VOLUME_INTRO_OUTRO = "+20%"

OUTPUT_FORMAT = "mp3"
BITRATE = "192k"

JINGLE_FILE = "jingle.mp3"
OUTRO_CLIP = "outro_clip.mp3"   # Clip sonore optionnel ajouté à la fin (ignoré s'il est absent)

PODCAST_NAME = "MyPodcast"   # Nom du podcast, utilisé dans l'intro
INTRO_TEXT = f"The {PODCAST_NAME} experience Bonus episode"

OUTRO_VOICE = "de-AT-JonasNeural"
OUTRO_RATE   = "-20%"
OUTRO_PITCH  = "-32Hz"
OUTRO_VOLUME = "+30%"

OUTRO_TEXT = (
    "Don't forget: "
    "if it comes apart... "
    "...it can be fixed! "
)

DIALOGUE_PAUSE_MS = 400
EXPERT_PRE_PAUSE_MS = 200
SHORT_GAP_MS = 800

# Distorsion intro
DISTORT_GAIN_DB = +12
CLIP_THRESHOLD_DB = -3.0
POST_DISTORT_GAIN_DB = -8

FADE_IN_MS = 10000
DUCK_DB = -14
TAIL_FADE_MS = 1500
# ────────────────────────────────────────────────


def preprocess_text(text: str) -> str:
    """Improve pronunciation for French technical content."""
    replacements = {
        "°C": "degrés Celsius",
        "°F": "degrés Fahrenheit",
        "→": "suivant : ",
        "⇒": "donc ",
        " / ": " slash ",
        " - ": " – ",
        "API": "A P I",
        "JSON": "Jayson",
        "GitHub": "Guit-hub",
        "Wi-Fi": "oui-fi",
        "USB": "U S B",
        "µl": "micro litres",
        "...": "… <break time='800ms'/>",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.strip()


async def generate_audio_clip(text: str, voice: str, output_path: Path, rate=None, pitch=None, volume=None):
    """Generate TTS audio with optional custom parameters."""
    
    communicate = edge_tts.Communicate(
        text=text,           # ← Texte brut (pas de SSML ici)
        voice=voice,
        rate=rate or RATE_EXPERT,
        pitch=pitch or PITCH_EXPERT,
        volume=volume or VOLUME_EXPERT,
    )
    
    await communicate.save(str(output_path))


def parse_dialogue(raw_text: str):
    pattern = re.compile(r"^(INTERVIEWER|EXPERT|EXPERT2)\s*:\s*(.*)$", re.IGNORECASE)
    dialogue = []
    current_speaker = None
    current_text_parts = []

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = pattern.match(line)
        if match:
            if current_speaker and current_text_parts:
                dialogue.append((current_speaker, " ".join(current_text_parts).strip()))
            current_speaker = match.group(1).upper()
            current_text_parts = [match.group(2).strip()]
        else:
            if current_speaker:
                current_text_parts.append(line.strip())

    if current_speaker and current_text_parts:
        dialogue.append((current_speaker, " ".join(current_text_parts).strip()))

    return dialogue


def apply_intro_distortion(intro_audio: AudioSegment) -> AudioSegment:
    """Apply simple distortion to spoken intro."""
    boosted_voice = intro_audio + DISTORT_GAIN_DB
    threshold_linear = 10 ** (CLIP_THRESHOLD_DB / 20.0)

    samples = boosted_voice.get_array_of_samples()

    clipped_samples = [
        max(min(int(s * threshold_linear), 32767), -32768)
        for s in samples
    ]

    raw_data = b"".join(
        int(sample).to_bytes(2, byteorder="little", signed=True)
        for sample in clipped_samples
    )

    distorted_voice = AudioSegment(
        data=raw_data,
        frame_rate=boosted_voice.frame_rate,
        sample_width=boosted_voice.sample_width,
        channels=boosted_voice.channels,
    )

    distorted_voice = distorted_voice + POST_DISTORT_GAIN_DB
    return distorted_voice


async def build_main_audio_from_dialogue(dialogue, script_folder: Path, temp_main: Path):
    if not dialogue:
        raise ValueError("Aucun dialogue valide trouvé.")

    audio_segments = []
    temp_files = []

    try:
        for i, (speaker, text) in enumerate(dialogue):
            processed = preprocess_text(text)
            temp_file = script_folder / f"temp_line_{i}.{OUTPUT_FORMAT}"
            temp_files.append(temp_file)

            if speaker == "INTERVIEWER":
                voice, rate, pitch, volume = VOICE_INTERVIEWER, RATE_INTERVIEWER, PITCH_INTERVIEWER, VOLUME_INTERVIEWER
            elif speaker == "EXPERT":
                voice, rate, pitch, volume = VOICE_EXPERT, RATE_EXPERT, PITCH_EXPERT, VOLUME_EXPERT
            elif speaker == "EXPERT2":
                voice, rate, pitch, volume = VOICE_EXPERT2, RATE_EXPERT2, PITCH_EXPERT2, VOLUME_EXPERT2
            else:
                continue

            print(f"   → Génération {speaker} avec {voice}...")

            await generate_audio_clip(processed, voice, temp_file, rate, pitch, volume)

            segment = AudioSegment.from_file(str(temp_file))
            audio_segments.append((speaker, segment))

        pause = AudioSegment.silent(duration=DIALOGUE_PAUSE_MS)
        expert_pre_pause = AudioSegment.silent(duration=EXPERT_PRE_PAUSE_MS)

        main_audio = AudioSegment.empty()
        for speaker, segment in audio_segments:
            if speaker in ["EXPERT", "EXPERT2"]:
                main_audio += expert_pre_pause
            main_audio += segment + pause

        main_audio.export(str(temp_main), format=OUTPUT_FORMAT, bitrate=BITRATE)

    finally:
        for temp_file in temp_files:
            if temp_file.exists():
                temp_file.unlink()

def build_outro(jingle: AudioSegment, outro_voice: AudioSegment, outro_clip) -> AudioSegment:
    """Build outro like in episode.py: Jingle + outro voice → optional outro clip"""
    # 1. Jingle with voice overlay
    jingle_outro = jingle.fade_in(4000)
    jingle_outro_low = jingle_outro + (-14)

    outro_overlay_pos = 2000                     # Voice starts 2s into jingle
    outro_section = jingle_outro_low.overlay(outro_voice, position=outro_overlay_pos)
    outro_section = outro_section.fade_out(2500)

    # 2. Optional outro clip at the end
    if outro_clip is None:
        return outro_section
    short_gap = AudioSegment.silent(duration=800)
    return outro_section + short_gap + outro_clip

async def main():
    script_folder = Path(__file__).parent.resolve()
    txt_files = list(script_folder.glob("*.txt"))

    if len(txt_files) == 0:
        print("Erreur : Aucun fichier .txt trouvé dans le dossier.")
        input("\nAppuyez sur Entrée pour fermer...")
        sys.exit(1)

    if len(txt_files) > 1:
        print("Erreur : Plusieurs fichiers .txt détectés. Gardez-en un seul.")
        for f in txt_files:
            print(f"  • {f.name}")
        input("\nAppuyez sur Entrée...")
        sys.exit(1)

    input_txt = txt_files[0]
    print(f"Traitement du fichier : {input_txt.name}\n")

    temp_main = script_folder / f"temp_main.{OUTPUT_FORMAT}"
    temp_intro = script_folder / f"temp_intro.{OUTPUT_FORMAT}"
    temp_outro = script_folder / f"temp_outro.{OUTPUT_FORMAT}"

    try:
        raw_text = input_txt.read_text(encoding="utf-8").strip()
        if not raw_text:
            print("Erreur : le fichier texte est vide.")
            input("\nAppuyez sur Entrée pour fermer...")
            return

        print(f"Texte chargé ({len(raw_text):,} caractères)")
        print("Analyse du dialogue...")
        dialogue = parse_dialogue(raw_text)

        if not dialogue:
            print("Erreur : aucun bloc INTERVIEWER:/EXPERT: détecté.")
            print("Exemple attendu :")
            print("INTERVIEWER: Bonjour")
            print("EXPERT: Bonjour, merci.")
            input("\nAppuyez sur Entrée pour fermer...")
            return

        print(f"{len(dialogue)} répliques détectées")

        print("Génération du contenu principal multi-voix...")
        await build_main_audio_from_dialogue(dialogue, script_folder, temp_main)

        print("Génération de l'intro...")
        await generate_audio_clip(
            text=INTRO_TEXT,
            voice=INTRO_VOICE,
            output_path=temp_intro,
            rate=RATE_INTRO_OUTRO,
            pitch=PITCH_INTRO_OUTRO,
            volume=VOLUME_INTRO_OUTRO,
        )

        print("Génération de l'outro...")
        await generate_audio_clip(
            text=OUTRO_TEXT,
            voice=OUTRO_VOICE,        # Now correctly uses Jonas
            output_path=temp_outro,
            rate=OUTRO_RATE,          # -20%
            pitch=OUTRO_PITCH,        # -32Hz (deep)
            volume=OUTRO_VOLUME,      # +30%
        )

        print("Assemblage final...")

        jingle_path = script_folder / JINGLE_FILE

        if not jingle_path.is_file():
            print(f"Erreur : jingle introuvable → {jingle_path}")
            return
        outro_clip_path = script_folder / OUTRO_CLIP
        if outro_clip_path.is_file():
            outro_clip = AudioSegment.from_file(str(outro_clip_path))
        else:
            outro_clip = None
            print(f"Clip de fin optionnel absent ({OUTRO_CLIP}) → ignoré")

        jingle = AudioSegment.from_file(str(jingle_path))

        intro_audio = AudioSegment.from_file(str(temp_intro))
        main_audio = AudioSegment.from_file(str(temp_main))
        outro_voice = AudioSegment.from_file(str(temp_outro))

        # Intro (unchanged)
        intro_audio = apply_intro_distortion(intro_audio)
        jingle_faded = jingle.fade_in(FADE_IN_MS)
        jingle_low = jingle_faded + DUCK_DB
        intro_section = jingle_low.overlay(intro_audio, position=FADE_IN_MS // 2)
        intro_section = intro_section.fade_out(TAIL_FADE_MS)

        short_gap = AudioSegment.silent(duration=SHORT_GAP_MS)

        # === NEW OUTRO ===
        outro_section = build_outro(jingle, outro_voice, outro_clip)

        full_episode = (
            intro_section +
            short_gap +
            main_audio +
            short_gap * 2 +      # a bit more breathing room before outro
            outro_section
        )

        full_episode = full_episode.normalize()

        final_filename = f"FINAL_{input_txt.stem}.{OUTPUT_FORMAT}"
        final_path = script_folder / final_filename
        full_episode.export(str(final_path), format=OUTPUT_FORMAT, bitrate=BITRATE)

        duration_s = len(full_episode) / 1000
        file_size_mb = final_path.stat().st_size / (1024 * 1024)

        print("\n" + "═" * 50)
        print("✓ Épisode créé avec succès !")
        print(f"  Fichier     : {final_filename}")
        print(f"  Durée       : {duration_s:.0f} secondes")
        print(f"  Taille      : {file_size_mb:.1f} Mo")
        print("═" * 50 + "\n")

    except edge_tts.exceptions.NoAudioReceived:
        print("Erreur TTS : aucun audio reçu (connexion internet ou texte trop long ?)")
    except Exception as e:
        print("Erreur pendant l'exécution :")
        print(f"  {type(e).__name__}: {e}")
        print("\nVérifiez que :")
        print("• pydub et ffmpeg sont installés correctement")
        print("• Le jingle existe dans le dossier")
        print("• Le fichier texte respecte bien le format INTERVIEWER:/EXPERT:")
        print("• Les fichiers temporaires audio ont bien été créés")
    finally:
        for temp in [temp_main, temp_intro, temp_outro]:
            if temp.exists():
                temp.unlink()

    input("\nAppuyez sur Entrée pour fermer la fenêtre...")


if __name__ == "__main__":
    asyncio.run(main())
