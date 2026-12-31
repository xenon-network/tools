import asyncio
import edge_tts
import os
import subprocess

# --- Настройки ---
MAX_CONCURRENT = 5  # Оптимальное число параллельных запросов
VOICE = "en-US-AndrewNeural"
OUTPUT_DIR = "output_audio"  # Папка для готовых файлов
INPUT_FILE = "data1.txt"
TEMP_DIR = "temp_audio_lines"

def get_next_output_filename(directory):
    """Находит первый свободный номер для файла b<number>.mp3."""
    index = 0
    while True:
        filename = f"b{index}.mp3"
        filepath = os.path.join(directory, filename)
        if not os.path.exists(filepath):
            return filepath
        index += 1

async def generate_line_audio(text, index, semaphore):
    """Генерирует аудио для одной строки с ограничением параллелизма."""
    async with semaphore:
        temp_file = os.path.join(TEMP_DIR, f"line_{index:05d}.mp3")
        
        # Если файл уже существует (прерванный запуск), пропускаем генерацию
        if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
            print(f"⏩ Строка {index} уже обработана ранее")
            return temp_file

        try:
            # Небольшая задержка для распределения нагрузки
            await asyncio.sleep(0.1 * (index % 3))
            
            communicate = edge_tts.Communicate(text, VOICE)
            await communicate.save(temp_file)
            print(f"✓ Строка {index} обработана")
            return temp_file
        except Exception as e:
            print(f"✗ Ошибка в строке {index}: {e}")
            if os.path.exists(temp_file):
                os.remove(temp_file)
            return None

async def main():
    # 1. Подготовка папок
    if not os.path.exists(TEMP_DIR):
        os.makedirs(TEMP_DIR)
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # 2. Определяем имя для нового файла (b0.mp3, b1.mp3...)
    final_output_path = get_next_output_filename(OUTPUT_DIR)
    print(f"Новый файл будет сохранен как: {final_output_path}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"Найдено строк: {len(lines)}. Начинаю параллельную обработку...")

    # 3. Параллельная обработка с ограничением
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [generate_line_audio(line, i, semaphore) for i, line in enumerate(lines)]
    
    # return_exceptions=True позволяет продолжить, если одна из задач упадет
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Сбор успешных файлов
    successful_files = [r for r in results if isinstance(r, str) and os.path.exists(r)]
    successful_files.sort()  # Сортируем по имени для сохранения порядка

    print(f"Успешно обработано: {len(successful_files)} из {len(lines)}")

    if not successful_files:
        print("Нет файлов для склейки.")
        return

    # 5. Склейка через FFmpeg
    list_file = os.path.join(TEMP_DIR, "file_list.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for file_path in successful_files:
            f.write(f"file '{os.path.abspath(file_path)}'\n")

    print("Склеиваю аудио...")
    try:
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c", "copy", final_output_path
        ], check=True, capture_output=True)
        print(f"Готово! Файл: {final_output_path}")
    except subprocess.CalledProcessError as e:
        print(f"Ошибка склейки: {e.stderr.decode()}")

if __name__ == "__main__":
    asyncio.run(main())
