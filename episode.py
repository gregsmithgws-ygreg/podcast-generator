import asyncio
import edge_tts
from pathlib import Path
import sys
from pydub import AudioSegment

# ────────────────────────────────────────────────
# Configuration
# ────────────────────────────────────────────────
PODCAST_NAME = "MyPodcast"                # Nom du podcast, utilisé dans l'intro
INTRO_TEXT   = f"The {PODCAST_NAME} experience"   # Texte de l'intro (adaptez la graphie à la prononciation voulue)

VOICE       = "fr-FR-VivienneMultilingualNeural"      # Main content voice (French)
INTRO_VOICE = "fr-FR-HenriNeural"         # Energetic intro voice

# Deep, slow voice for the spoken outro
OUTRO_VOICE = "de-AT-JonasNeural"

# Deep, slow outro voice settings
OUTRO_RATE   = "-20%"                     # Slower, more deliberate
OUTRO_PITCH  = "-32Hz"                    # Very deep gravelly voice
OUTRO_VOLUME = "+30%"                     # Commanding presence

RATE   = "-8%"                            # Main content
PITCH  = "+1Hz"
VOLUME = "+20%"

OUTPUT_FORMAT = "mp3"
BITRATE       = "192k"

JINGLE_FILE   = "jingle.mp3"
OUTRO_CLIP    = "outro_clip.mp3"        # Clip sonore optionnel ajouté à la toute fin (ignoré s'il est absent)


# Outro text (English)
OUTRO_TEXT = (
    "Don't forget: "
    "if it comes apart... "
    "...it can be fixed! "
)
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
        text=text,
        voice=voice,
        rate=rate or RATE,
        pitch=pitch or PITCH,
        volume=volume or VOLUME,
    )
    await communicate.save(str(output_path))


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

    temp_main   = script_folder / f"temp_main.{OUTPUT_FORMAT}"
    temp_intro  = script_folder / f"temp_intro.{OUTPUT_FORMAT}"
    temp_outro  = script_folder / f"temp_outro.{OUTPUT_FORMAT}"

    try:
        # 1. Read & preprocess main text
        raw_text = input_txt.read_text(encoding="utf-8").strip()
        if not raw_text:
            print("Erreur : le fichier texte est vide.")
            return

        processed_text = preprocess_text(raw_text)
        print(f"Texte chargé et prétraité ({len(processed_text):,} caractères)")
        def split_text_for_tts(text: str, max_chars: int = 2800) -> list[str]:
            """Découpe intelligemment le texte pour éviter les coupures edge_tts."""
            chunks = []
            current = ""
            # Découpage sur les points pour garder des phrases complètes
            sentences = text.replace("…", "...").split(". ")
    
            for sentence in sentences:
                candidate = (current + ". " + sentence if current else sentence).strip()
                if len(candidate) > max_chars and current:
                    chunks.append(current.strip() + ".")
                    current = sentence
                else:
                    current = candidate
            if current:
                chunks.append(current.strip() + ".")
    
            return [c for c in chunks if c.strip()]
        # 2. Generate main content (découpé)
        print("Génération du contenu principal (découpé)...")
        main_chunks = split_text_for_tts(processed_text)
        print(f"  → {len(main_chunks)} parties générées")

        temp_main_parts = []
        for i, chunk in enumerate(main_chunks):
            part_path = script_folder / f"temp_main_part_{i:03d}.{OUTPUT_FORMAT}"
            print(f"  Partie {i+1}/{len(main_chunks)} ({len(chunk)} caractères)")
            await generate_audio_clip(chunk, VOICE, part_path)
            temp_main_parts.append(part_path)

        # Combinaison des parties
        print("Assemblage des parties du contenu principal...")
        main_audio = AudioSegment.empty()
        for part in temp_main_parts:
            main_audio += AudioSegment.from_file(str(part))
            main_audio += AudioSegment.silent(duration=300)  # petite pause naturelle

        # 3. Generate intro
        print("Génération de l'intro...")
        await generate_audio_clip(INTRO_TEXT, INTRO_VOICE, temp_intro)

        # 4. Generate outro voice
        print("Génération de l'outro...")
        await generate_audio_clip(
            OUTRO_TEXT,
            OUTRO_VOICE,
            temp_outro,
            rate=OUTRO_RATE,
            pitch=OUTRO_PITCH,
            volume=OUTRO_VOLUME
        )

        # 5. Load audio files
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
        
        outro_voice = AudioSegment.from_file(str(temp_outro))

        # ────────────────────────────────
        # Intro with distortion (kept as before)
        # ────────────────────────────────
        DISTORT_GAIN_DB = +12
        CLIP_THRESHOLD_DB = -3.0
        POST_DISTORT_GAIN_DB = -8

        boosted = intro_audio + DISTORT_GAIN_DB
        threshold = 10 ** (CLIP_THRESHOLD_DB / 20.0)
        samples = boosted.get_array_of_samples()
        clipped = [max(min(s * threshold, 32767), -32768) for s in samples]

        distorted = AudioSegment(
            data=bytearray(b''.join(int(round(c)).to_bytes(2, 'little', signed=True) for c in clipped)),
            frame_rate=boosted.frame_rate,
            sample_width=boosted.sample_width,
            channels=boosted.channels
        )
        distorted = distorted + POST_DISTORT_GAIN_DB
        intro_audio = distorted

        FADE_IN_MS = 10000
        jingle_faded = jingle.fade_in(FADE_IN_MS)
        intro_section = (jingle_faded + (-14)).overlay(intro_audio, position=FADE_IN_MS // 2)
        intro_section = intro_section.fade_out(1500)

        short_gap = AudioSegment.silent(duration=800)

        # ────────────────────────────────
        # OUTRO: Jingle + Voice → optional outro clip
        # ────────────────────────────────
        # 1. Jingle with outro voiceover
        jingle_outro = jingle.fade_in(4000)
        jingle_outro_low = jingle_outro + (-14)

        outro_overlay_pos = 2000                     # Voice starts 2 seconds into the jingle
        outro_section = jingle_outro_low.overlay(outro_voice, position=outro_overlay_pos)
        outro_section = outro_section.fade_out(2500)

        # 2. Optional outro clip plays last (if present)

        # ────────────────────────────────
        # Build full episode
        # ────────────────────────────────
        full_episode = (
            intro_section +
            short_gap +
            main_audio +
            short_gap * 2 +
            outro_section         # Jingle + Voice first
        )

        if outro_clip is not None:
            full_episode += short_gap + outro_clip   # optional clip comes LAST

        full_episode = full_episode.normalize()

        # Export
        final_filename = f"FINAL_{input_txt.stem}.{OUTPUT_FORMAT}"
        final_path = script_folder / final_filename
        full_episode.export(str(final_path), format=OUTPUT_FORMAT, bitrate=BITRATE)

        duration_s = len(full_episode) / 1000
        file_size_mb = final_path.stat().st_size / (1024 * 1024)

        print("\n" + "═" * 60)
        print(f"✓ Épisode créé avec succès !")
        print(f"  Fichier          : {final_filename}")
        print(f"  Durée            : {duration_s:.0f} secondes")
        print(f"  Taille           : {file_size_mb:.1f} Mo")
        print(f"  Outro            : Jingle + voix de fin" + (" + clip de fin" if outro_clip is not None else ""))
        print("═" * 60 + "\n")

        # Cleanup
        for temp in [temp_main, temp_intro, temp_outro] + temp_main_parts:
            if temp.exists():
                temp.unlink()

    except Exception as e:
        print(f"Erreur pendant l'exécution : {type(e).__name__}: {e}")

    input("\nAppuyez sur Entrée pour fermer la fenêtre...")


if __name__ == "__main__":
    asyncio.run(main())
