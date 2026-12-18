# Podcast Generator

> **English summary.** *Podcast Generator* is a set of four standalone Python scripts that turn a single text file into a finished MP3 podcast episode. Using `edge-tts` (Microsoft neural voices) and `pydub`/`ffmpeg`, each script builds an episode made of an intro jingle with a spoken intro, the narrated content, and an outro (jingle + spoken outro), with an optional sound clip at the very end. `episode.py` and `bonus.py` narrate plain text with one voice; `episode_2voix.py` and `interview.py` read dialogue files with lines prefixed by `INTERVIEWER:`, `EXPERT:` (and `EXPERT2:` for `interview.py`). The podcast name (`PODCAST_NAME`), voices and pronunciation table are configurable at the top of each script. Requires Python 3.9+, ffmpeg and internet access. Code under the MIT license; the bundled `jingle.mp3` is "15-Second Strum" by ViraMiller (Freesound), CC BY 4.0.

Ensemble de quatre scripts **Python** autonomes qui transforment **un fichier texte** en épisode de podcast **MP3** prêt à diffuser.

Chaque épisode est assemblé ainsi :

1. **Intro** : le jingle (`jingle.mp3`) en fondu, avec une intro parlée superposée (voix légèrement saturée) ;
2. **Contenu principal** : le texte du fichier `.txt`, lu par une voix de synthèse (ou plusieurs voix pour les interviews) ;
3. **Outro** : le jingle avec une voix de fin grave et posée ;
4. **Clip de fin (optionnel)** : un court MP3 ajouté tout à la fin, seulement s'il est présent dans le dossier.

La synthèse vocale utilise `edge-tts` (voix neuronales Microsoft) ; le montage audio utilise `pydub` et `ffmpeg`.

## Les 4 scripts

| Script | Type d'épisode | Voix du contenu | Fichier texte attendu |
|--------|----------------|-----------------|-----------------------|
| `episode.py` | Épisode classique | 1 voix | Texte simple |
| `bonus.py` | Épisode bonus | 1 voix | Texte simple |
| `episode_2voix.py` | Interview à 2 voix | Interviewer + expert | Dialogue `INTERVIEWER:` / `EXPERT:` |
| `interview.py` | Interview jusqu'à 3 voix | Interviewer + 2 experts | Dialogue `INTERVIEWER:` / `EXPERT:` / `EXPERT2:` |

## Prérequis

- **Python 3.9+**
- **ffmpeg** installé et accessible dans le `PATH` (utilisé par `pydub` pour lire et écrire les MP3)
- Un **accès Internet** : `edge-tts` appelle le service de synthèse vocale en ligne de Microsoft

```bash
git clone https://github.com/gregsmithgws-ygreg/podcast-generator.git
cd podcast-generator
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
```

Installation de ffmpeg :

- Windows : `winget install ffmpeg` (ou téléchargez une build et ajoutez son dossier `bin` au `PATH`)
- Debian / Ubuntu : `sudo apt install ffmpeg`
- macOS : `brew install ffmpeg`

## Utilisation

1. Placez **un seul** fichier `.txt` (encodage UTF-8) dans le dossier du script. S'il n'y en a aucun, ou s'il y en a plusieurs, le script s'arrête avec un message.
2. Lancez le script voulu :

```bash
python episode.py
```

3. L'épisode est enregistré dans le même dossier sous le nom `FINAL_<nom_du_texte>.mp3`.

### Format du fichier texte

**`episode.py` et `bonus.py`** : le texte de l'épisode, tel quel.

```text
Bienvenue dans ce nouvel épisode. Aujourd'hui, nous parlons de...
```

**`episode_2voix.py` et `interview.py`** : un dialogue, une réplique par bloc, chaque bloc commençant par le nom du locuteur suivi de `:`. Une réplique peut continuer sur plusieurs lignes.

```text
INTERVIEWER: Bonjour et bienvenue dans ce podcast.
EXPERT: Bonjour, merci de m'avoir invité.
EXPERT2: Bonjour à tous.
INTERVIEWER: Commençons par une première question...
```

- `INTERVIEWER:` : la personne qui pose les questions
- `EXPERT:` : le premier expert
- `EXPERT2:` : le second expert (pris en charge par `interview.py` ; ignoré par `episode_2voix.py`)

Les lignes placées avant le premier nom de locuteur sont ignorées.

## Configuration

Les réglages se trouvent en haut de chaque script.

| Réglage | Rôle |
|---------|------|
| `PODCAST_NAME` | Nom du podcast (par défaut `"MyPodcast"`), utilisé dans l'intro parlée (et dans l'outro de `bonus.py`) |
| `INTRO_TEXT` | Texte de l'intro, construit à partir de `PODCAST_NAME`. Vous pouvez adapter la graphie pour obtenir la prononciation voulue |
| `OUTRO_TEXT` | Texte lu par la voix de fin |
| `VOICE`, `INTRO_VOICE`, `OUTRO_VOICE`, `VOICE_INTERVIEWER`, `VOICE_EXPERT`, `VOICE_EXPERT2` | Voix `edge-tts` utilisées (liste : `edge-tts --list-voices`) |
| `RATE`, `PITCH`, `VOLUME` (et variantes `RATE_EXPERT`, etc.) | Débit, hauteur et volume de chaque voix |
| `JINGLE_FILE` | Fichier du jingle (`jingle.mp3`) |
| `OUTRO_CLIP` | Clip de fin optionnel (`outro_clip.mp3`) |
| `OUTPUT_FORMAT`, `BITRATE` | Format et débit du MP3 final |

### Table de prononciation

La fonction `preprocess_text()` remplace certains symboles et sigles avant la synthèse, pour améliorer la prononciation en français. La table fournie est un **exemple générique** :

```python
replacements = {
    "°C": "degrés Celsius",
    "API": "A P I",
    "JSON": "Jayson",
    "GitHub": "Guit-hub",
    "Wi-Fi": "oui-fi",
    ...
}
```

Ajoutez-y vos propres termes (noms de produits, sigles, unités…) sous la forme `"terme": "prononciation"`.

### Clip de fin optionnel

Aucun clip de fin n'est fourni. Pour en ajouter un, placez un fichier MP3 nommé `outro_clip.mp3` dans le dossier du script (ou changez `OUTRO_CLIP`). Si le fichier est absent, le script affiche un court message et termine l'épisode sans ce clip.

## Fichiers audio et attribution

- `jingle.mp3` : **"15-Second Strum"** par **ViraMiller**, disponible sur Freesound : https://freesound.org/people/ViraMiller/sounds/745885/ — sous licence **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)**.
- Les clips de fin optionnels ne sont **pas fournis** : vous pouvez ajouter votre propre MP3 (voir ci-dessus). Vérifiez que vous avez le droit d'utiliser les sons que vous ajoutez.

## Licence

- Code : licence **MIT** (voir [`LICENSE`](LICENSE)).
- `jingle.mp3` : **CC BY 4.0**, © ViraMiller (voir « Fichiers audio et attribution »).
