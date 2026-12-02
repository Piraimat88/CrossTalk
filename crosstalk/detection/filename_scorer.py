from pathlib import Path


# All scoring rules live here, in one place, so they can be adjusted later.
#essentially, scores how likely a file is to be a canary based on its name and content.

# A name with this many words or more starts to look like a sentence.
WORD_COUNT_THRESHOLD = 4

# A name with this many characters or more (not counting the extension) starts to look like a sentence.
LENGTH_THRESHOLD = 30

# Sentence words. they are rarely found in abundance in file names; their presence is a strong indicator.
SENTENCE_WORDS = {
    "the", "a", "an", "i", "you", "we", "me", "my", "your",
    "is", "are", "to", "for", "of", "and", "this", "that",
    "please", "can", "could", "will", "hey", "need", "send", "bring",
    "when", "before", "after", "with",
}

# How many sentence words a name needs before the rule adds points.
SENTENCE_WORDS_MIN_HITS = 2


# Characters that are rarely found in file names. should raise suspicion if they are present.
UNUSUAL_CHARACTERS = {" ", "!", "@", "#", "$", "%", "^", "&", "*", "(", ")", "+", "=", "{", "}", "[", "]", "|", ":", ";", "\"", "'", "<", ">", ",", "?"}


# How many points each rule adds to the score. The higher the score, the more likely the file is a canary.
POINTS = {
    "word_count": 2,
    "sentence_words": 2,
    "length": 1,
    "unusual_characters": 2,
}

# A name is flagged when its score is over this number. This is the threshold for considering a file name suspicious.
FLAG_THRESHOLD = 3

#main functionality
def score_filename(name):
    """Return a scorefor how sentence-like a file name is. (higher = more message-like)."""
    stem = Path(name).stem  # Get the file name without the extension
    words = stem.lower().replace("_", " ").replace("-", " ").replace(".", " ").split()  # Split the name into words, ignoring case and underscores

    score = 0

    if len(words) >= WORD_COUNT_THRESHOLD:
        score += POINTS["word_count"]

    sentence_word_hits = 0
    for word in words:
        if word in SENTENCE_WORDS:
            sentence_word_hits += 1
    if sentence_word_hits >= SENTENCE_WORDS_MIN_HITS:
        score += POINTS["sentence_words"]

    if len(stem) >= LENGTH_THRESHOLD:
        score += POINTS["length"]

    for character in stem:
        if character in UNUSUAL_CHARACTERS:
            score += POINTS["unusual_characters"]
            break  # Only count once, even if multiple unusual characters are present

    return score