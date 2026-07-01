import tkinter as tk
from tkinter import font, filedialog
from openai import OpenAI
import httpx
import threading
from datetime import datetime
import sqlite3
import re
import os

# ---------------------- VOICE PROCESSING (NEW) ----------------------
def select_audio_file():
    audio_path = filedialog.askopenfilename(
        title="Select Audio File",
        filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.m4a")]
    )
    if not audio_path:
        return
    threading.Thread(target=lambda: process_audio_file(audio_path), daemon=True).start()

def process_audio_file(path):
    global client
    if not client:
        print("OpenAI client is not initialized.")
        return
    try:
        with open(path, "rb") as f:
            transcript = client.audio.transcriptions.create(
                file=f,
                model="whisper-1"
            )
        text = transcript.text.strip()
        if not text:
            return
        def insert_and_send():
            entry.delete("1.0", tk.END)
            entry.insert("1.0", text)
            entry.config(fg=TEXT_PRIMARY)  # Fix: Reset text color
            send_message()
        root.after(0, insert_and_send)
    except Exception as e:
        print("Audio error:", e)

# ---------------------- ORIGINAL CODE ----------------------
def get_current_date_info():
    now = datetime.now()
    return now.strftime("Today is %Y-%m-%d (%A) and the current time is %H:%M.")

SYSTEM_PROMPT = """You are Hero AI, a highly intelligent and helpful assistant created by Hirad Nobari.
Please provide accurate, well-structured, and clear answers. 
Always respond in english by default unless the user asks in another language."""

db_lock = threading.Lock()

def init_db():
    import os
    # پاک کردن کامل فایل دیتابیس قبلی برای ساخت یک دیتابیس کاملاً سالم و جدید
    if os.path.exists("chat_history.db"):
        os.remove("chat_history.db")
        print("Old database deleted. Creating a fresh one...")

    conn = sqlite3.connect("chat_history.db", check_same_thread=False)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            is_user INTEGER,
            content TEXT,
            timestamp TEXT,
            FOREIGN KEY (chat_id) REFERENCES chats (id)
        )
    ''')
    
    conn.commit()
    return conn
db_conn = init_db()
current_chat_id = None
chat_id_map = []   # <--- این خط را اضافه کنید


# Security Warning: It's better to use environment variables for API keys
# API_KEY = os.getenv("OPENAI_API_KEY") 
API_KEY = "sk-62eaorq9OXUfa2hqfx5vjxHzLWmnMm57s8Fr8eC2Rq0MgiOf"
BASE_URL = "https://api.gapgpt.app/v1"
MODEL_NAME = "gapgpt-qwen-3.5"

# Fix: Initialize client as None first
client = None
try:
    custom_http_client = httpx.Client(
        timeout=httpx.Timeout(connect=15.0, read=120.0, write=15.0, pool=15.0),
        limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
    )
    client = OpenAI(
        api_key=API_KEY,
        base_url=BASE_URL,
        http_client=custom_http_client,
        max_retries=3
    )
except Exception as e:
    print(f"Error creating OpenAI client: {e}")

def build_message_history(chat_id, limit=15):
    cursor = db_conn.cursor()
    cursor.execute('''
        SELECT is_user, content FROM messages 
        WHERE chat_id=? ORDER BY id DESC LIMIT ?
    ''', (chat_id, limit))
    rows = cursor.fetchall()
    rows.reverse()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for is_user, content in rows:
        messages.append({"role": "user" if is_user else "assistant", "content": content})
    return messages

def ask_ai(messages_payload):
    if not client:
        return "⚠️ AI Client not initialized."
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages_payload,
            temperature=0.6,
            max_tokens=1024,
            top_p=0.9
        )
        return response.choices[0].message.content.strip()
    except httpx.TimeoutException:
        return "⚠️ Server timeout."
    except Exception as e:
        print("AI Error:", e)
        return "⚠️ Server error."

root = tk.Tk()
root.title("HIRO AI")
root.geometry("1100x700")
root.configure(bg="#0a0e1a")

PRIMARY_ORANGE = "#ff6b35"
DARK_BG = "#0a0e1a"
CARD_BG = "#131829"
BORDER_COLOR = "#2a2a3e"
TEXT_PRIMARY = "#ffffff"
TEXT_SECONDARY = "#a0a0a0"

title_font = font.Font(family="Segoe UI", size=24, weight="bold")
message_font = font.Font(family="Segoe UI", size=11)
input_font = font.Font(family="Segoe UI", size=12)
time_font = font.Font(family="Segoe UI", size=9)

sidebar_frame = tk.Frame(root, bg="#0d111c", width=250, highlightbackground=BORDER_COLOR, highlightthickness=1)
sidebar_frame.pack(side=tk.LEFT, fill=tk.Y)

main_frame = tk.Frame(root, bg=DARK_BG)
main_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

new_chat_btn = tk.Button(
    sidebar_frame, text="+ New Chat", command=lambda: create_new_chat(),
    font=("Segoe UI", 12, "bold"), bg=PRIMARY_ORANGE, fg="#ffffff",
    relief=tk.FLAT, pady=10, cursor="hand2")
new_chat_btn.pack(fill=tk.X, padx=15, pady=15)

history_listbox = tk.Listbox(
    sidebar_frame, bg="#0d111c", fg=TEXT_PRIMARY,
    selectbackground=CARD_BG, selectforeground=PRIMARY_ORANGE,
    font=("Segoe UI", 11), relief=tk.FLAT, highlightthickness=0,
    activestyle="none"
)
history_listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

header_frame = tk.Frame(main_frame, bg=DARK_BG)
header_frame.pack(pady=10, fill=tk.X)

logo_title_frame = tk.Frame(header_frame, bg=DARK_BG)
logo_title_frame.pack()

tk.Label(logo_title_frame, text="⚡", fg="#ffffff",
         bg=PRIMARY_ORANGE, font=("Segoe UI", 24)).pack(side=tk.LEFT, padx=5)
tk.Label(logo_title_frame, text="HIRO AI", fg=TEXT_PRIMARY,
         bg=DARK_BG, font=title_font).pack(side=tk.LEFT, padx=5)

chat_container = tk.Frame(main_frame, bg=CARD_BG,
                          highlightbackground=BORDER_COLOR,
                          highlightthickness=1)
chat_container.pack(padx=20, pady=5, fill=tk.BOTH, expand=True)

canvas = tk.Canvas(chat_container, bg=CARD_BG, highlightthickness=0)
scrollbar = tk.Scrollbar(chat_container, orient="vertical",
                         command=canvas.yview, bg=CARD_BG)
scrollable_frame = tk.Frame(canvas, bg=CARD_BG)
canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

def on_frame_configure(event):
    canvas.configure(scrollregion=canvas.bbox("all"))

def on_canvas_configure(event):
    canvas.itemconfig(canvas_window, width=event.width)

scrollable_frame.bind("<Configure>", on_frame_configure)
canvas.bind("<Configure>", on_canvas_configure)
canvas.configure(yscrollcommand=scrollbar.set)
canvas.pack(side="left", fill="both", expand=True)
scrollbar.pack(side="right", fill="y")

# Fix: Added Mousewheel Scroll Binding
def on_mousewheel(event):
    canvas.yview_scroll(int(-1*(event.delta/120)), "units")

canvas.bind_all("<MouseWheel>", on_mousewheel)  # Windows/macOS
canvas.bind_all("<Button-4>", lambda e: canvas.yview_scroll(-1, "units")) # Linux
canvas.bind_all("<Button-5>", lambda e: canvas.yview_scroll(1, "units"))  # Linux

input_container = tk.Frame(
    main_frame, bg=CARD_BG,
    highlightbackground=BORDER_COLOR, highlightthickness=1
)
input_container.pack(padx=20, pady=10, fill=tk.X)

# ---------------------- ADDED: VOICE BUTTON ----------------------
voice_btn = tk.Button(
    input_container, text="🎤", font=("Segoe UI", 14),
    bg="#1e1e2e", fg="#ffffff", relief=tk.FLAT,
    cursor="hand2", command=select_audio_file
)
voice_btn.pack(side=tk.LEFT, padx=10)

send_btn = tk.Button(
    input_container, text="➤", command=lambda: send_message(),
    font=("Segoe UI", 14), bg=PRIMARY_ORANGE,
    fg="#ffffff", relief=tk.FLAT, cursor="hand2"
)
send_btn.pack(side=tk.LEFT, padx=10, pady=10)

entry = tk.Text(
    input_container, font=input_font, bg=CARD_BG,
    fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
    relief=tk.FLAT, height=1
)
entry.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=10)

placeholder = "Ask me anything..."
entry.insert("1.0", placeholder)
entry.config(fg=TEXT_SECONDARY)

def on_entry_click(event):
    if entry.get("1.0", "end-1c") == placeholder:
        entry.delete("1.0", tk.END)
        entry.config(fg=TEXT_PRIMARY)

def on_focus_out(event):
    if entry.get("1.0", "end-1c").strip() == "":
        entry.insert("1.0", placeholder)
        entry.config(fg=TEXT_SECONDARY)

entry.bind("<FocusIn>", on_entry_click)
entry.bind("<FocusOut>", on_focus_out)

# ---------------------- YOUR REMAINING ORIGINAL CODE ----------------------
def get_current_time():
    return datetime.now().strftime("%I:%M %p")

def load_history_list():
    global chat_id_map
    history_listbox.delete(0, tk.END)
    chat_id_map.clear()
    cursor = db_conn.cursor()
    cursor.execute("SELECT id, title FROM chats ORDER BY created_at DESC")
    chats = cursor.fetchall()
    for chat in chats:
        chat_id_map.append(chat[0])
        display_title = chat[1][:25] + "..." if len(chat[1]) > 25 else chat[1]
        history_listbox.insert(tk.END, display_title)

def create_new_chat(title="New Conversation"):
    global current_chat_id
    with db_lock:
        cursor = db_conn.cursor()
        cursor.execute("INSERT INTO chats (title) VALUES (?)", (title,))
        db_conn.commit()
        current_chat_id = cursor.lastrowid
    load_history_list()
    history_listbox.selection_set(0)
    clear_chat_ui()
    show_empty_state()

def load_selected_chat(event=None):
    global current_chat_id
    selection = history_listbox.curselection()
    if not selection:
        return
    index = selection[0]
    chat_id = chat_id_map[index]
    if chat_id == current_chat_id:
        return 
    current_chat_id = chat_id
    clear_chat_ui()
    cursor = db_conn.cursor()
    cursor.execute("SELECT is_user, content, timestamp FROM messages WHERE chat_id=? ORDER BY id ASC",
                   (chat_id,))
    messages = cursor.fetchall()
    if not messages:
        show_empty_state()
    else:
        for msg in messages:
            display_message(msg[1], bool(msg[0]), msg[2])

history_listbox.bind("<<ListboxSelect>>", load_selected_chat)

def clear_chat_ui():
    for widget in scrollable_frame.winfo_children():
        widget.destroy()

def show_empty_state():
    empty_frame = tk.Frame(scrollable_frame, bg=CARD_BG)
    empty_frame.pack(pady=50)
    tk.Label(empty_frame, text="Start a conversation...", fg=TEXT_SECONDARY,
             bg=CARD_BG, font=("Segoe UI", 12, "italic")).pack()

def save_message(chat_id, is_user, content, timestamp):
    with db_lock:  # Fix: Thread safety for database
        cursor = db_conn.cursor()
        cursor.execute("INSERT INTO messages (chat_id, is_user, content, timestamp) VALUES (?, ?, ?, ?)",
                       (chat_id, 1 if is_user else 0, content, timestamp))
        if is_user:
            cursor.execute("SELECT COUNT(*) FROM messages WHERE chat_id=?", (chat_id,))
            if cursor.fetchone()[0] == 1:
                new_title = content[:30].replace('\n', ' ')
                cursor.execute("UPDATE chats SET title=? WHERE id=?", (new_title, chat_id))
                current_selection = history_listbox.curselection()
                load_history_list()
                if current_selection:
                    history_listbox.selection_set(current_selection[0])   
        db_conn.commit()

def update_wraplength(event, label):
    wrap_width = event.width - 100
    if wrap_width > 100:
        label.configure(wraplength=wrap_width)

def display_message(text, is_user=True, timestamp=None):
    for widget in scrollable_frame.winfo_children():
        if isinstance(widget, tk.Frame) and len(widget.winfo_children()) == 1:
            lbl = widget.winfo_children()[0]
            if isinstance(lbl, tk.Label) and lbl.cget("text") == "Start a conversation...":
                widget.destroy()
    if not timestamp:
        timestamp = get_current_time()
    message_frame = tk.Frame(scrollable_frame, bg=CARD_BG)
    message_frame.pack(fill=tk.X, pady=10, padx=10)
    avatar_bg = "#1e1e2e" if is_user else PRIMARY_ORANGE
    avatar_text = "👤" if is_user else "⚡"
    avatar = tk.Label(message_frame, text=avatar_text,
                      bg=avatar_bg, fg="#ffffff",
                      font=("Segoe UI", 16), width=2)
    avatar.pack(side=tk.LEFT, anchor="n", padx=(0, 10))
    content_frame = tk.Frame(message_frame, bg=CARD_BG)
    content_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
    msg_header_frame = tk.Frame(content_frame, bg=CARD_BG)
    msg_header_frame.pack(anchor="w")
    name_label = tk.Label(msg_header_frame, text="You" if is_user else "AI",
                          fg=TEXT_PRIMARY, bg=CARD_BG,
                          font=("Segoe UI", 10, "bold"))
    name_label.pack(side=tk.LEFT, padx=(0, 10))
    time_label = tk.Label(msg_header_frame, text=timestamp, fg=TEXT_SECONDARY, bg=CARD_BG, font=time_font)
    time_label.pack(side=tk.LEFT)
    msg_bg = "#2a1f1a" if is_user else "#1a1a2e"
    is_persian = bool(re.search('[\u0600-\u06FF]', text))
    align_justify = tk.RIGHT if is_persian else tk.LEFT
    align_anchor = "e" if is_persian else "w"
    message_text = tk.Label(
        content_frame, text=text, fg=TEXT_PRIMARY, bg=msg_bg,
        font=message_font, justify=align_justify,
        anchor=align_anchor, padx=20, pady=12
    )
    message_text.pack(anchor=align_anchor, pady=(5, 0), fill=tk.X)
    content_frame.bind("<Configure>", lambda e, l=message_text: update_wraplength(e, l))
    canvas.update_idletasks()
    canvas.yview_moveto(1.0)

typing_frame_ref = None

def show_typing_indicator():
    global typing_frame_ref
    typing_frame_ref = tk.Frame(scrollable_frame, bg=CARD_BG)
    typing_frame_ref.pack(fill=tk.X, pady=10, padx=10)
    tk.Label(typing_frame_ref, text="⚡", bg=PRIMARY_ORANGE,
             fg="#ffffff", font=("Segoe UI", 16), width=2).pack(side=tk.LEFT, anchor="n", padx=(0, 10))
    tk.Label(typing_frame_ref, text=" Processing...",
             fg=PRIMARY_ORANGE, bg=CARD_BG,
             font=("Segoe UI", 11)).pack(side=tk.LEFT)
    canvas.update_idletasks()
    canvas.yview_moveto(1.0)

def remove_typing_indicator():
    global typing_frame_ref
    if typing_frame_ref and typing_frame_ref.winfo_exists():
        typing_frame_ref.destroy()

def send_message():
    global current_chat_id
    message = entry.get("1.0", "end-1c").strip()
    if not message or message == placeholder:
        return
    if current_chat_id is None:
        create_new_chat()
    timestamp = get_current_time()
    display_message(message, is_user=True, timestamp=timestamp)
    save_message(current_chat_id, True, message, timestamp)
    
    entry.delete("1.0", tk.END)
    send_btn.config(state=tk.DISABLED)
    show_typing_indicator()
    messages_payload = build_message_history(current_chat_id, limit=15)
    
    def get_response(payload):
        response = ask_ai(payload)
        root.after(0, lambda: handle_ai_response(response))
        
    threading.Thread(target=get_response, args=(messages_payload,), daemon=True).start()

def handle_ai_response(response):
    timestamp = get_current_time()
    remove_typing_indicator()
    display_message(response, is_user=False, timestamp=timestamp)
    save_message(current_chat_id, False, response, timestamp)
    send_btn.config(state=tk.NORMAL)

# Fix: Improved Enter key binding
def on_enter_pressed(event):
    if event.state & 0x1:  # Shift is held down
        return None        # Allow default newline
    send_message()
    return "break"         # Prevent default newline

entry.bind("<Return>", on_enter_pressed)

# ---------------------- INITIALIZATION ----------------------
load_history_list()
if history_listbox.size() > 0:
    history_listbox.selection_set(0)
    load_selected_chat()
else:
    create_new_chat()

root.mainloop()
