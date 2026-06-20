from gtts import gTTS

text = input("Enter text: ")

tts = gTTS(text=text, lang='ta')  #english - en # sinhala - si
tts.save("output_tamil.mp3")

print("Saved as output.mp3")