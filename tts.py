from gtts import gTTS
from playsound3 import playsound
import os
import time

text = input("Enter text: ")

file = "temp_sinhala.mp3"

# 1. Generate speech
tts = gTTS(text=text, lang='si') #english - en # sinhala - si
tts.save(file)

# 2. Play audio (blocking)
playsound(file)

# 3. Ensure file is released
time.sleep(0.5)

# 4. Delete file
try:
    os.remove(file)
except Exception as e:
    print("Could not delete file:", e)

print("Done.")