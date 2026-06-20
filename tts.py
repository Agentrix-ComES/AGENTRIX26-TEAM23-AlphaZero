from gtts import gTTS
from playsound3 import playsound
import os
import time

text = input("Enter text: ")

file = "temp_sinhala.mp3"

# Generate speech
tts = gTTS(text=text, lang='si') #english - en #sinhala - si #tamil-ta
tts.save(file)

playsound(file)

time.sleep(0.5)

# Delete file
try:
    os.remove(file)
except Exception as e:
    print("Could not delete file:", e)

print("Done.")