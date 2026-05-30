import pyautogui
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
img = pyautogui.screenshot()
img.save(r'C:\asistente\test_screen.png')
print('Screenshot guardado OK')