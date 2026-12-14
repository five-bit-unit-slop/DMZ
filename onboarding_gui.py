# tkinter onboarding: vraagt om wifi en stuurt t via bluetooth naar de pico.
# draait op je pc, dus de pi hoeft het wachtwoord niet te bewaren.
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from nus_client import connect

PICO_NAAM = "PICO_setup_ble" # hierop adverteert de pico in setup mode
SCAN_TIMEOUT = 12
WACHT_TIMEOUT = 45

berichten = queue.Queue() # worker thread praat hierdoor met de ui
bezig = False


def log(tekst): # zet tekst in de queue voor de ui
    berichten.put(("log", tekst))


def klaar(ok, tekst): # onboarding is klaar (of mislukt)
    berichten.put(("klaar", (ok, tekst)))


def lees_antwoord(conn): # de pico zegt ok,wifi,<ip> of err,...
    buffer = ""

    while True:
        data = conn.read(timeout=WACHT_TIMEOUT) # nus-client geeft een byte stream

        if not data:
            return False, "geen antwoord van de pico"

        buffer += data.decode("utf-8", "replace")

        while "\n" in buffer:
            regel, buffer = buffer.split("\n", 1)
            regel = regel.strip()

            if not regel:
                continue

            log("[BT] " + regel)

            if regel.startswith("ok,wifi,"):
                return True, regel.split(",", 2)[2]

            if regel.startswith("err,"):
                return False, regel


def onboarden(naam, ssid, wachtwoord): # draait in een thread, anders bevriest tk
    try:
        log("[BT] zoeken naar " + naam)

        with connect(name=naam, timeout=SCAN_TIMEOUT) as conn:
            log("[BT] verbonden, wifi sturen")
            conn.write("wifi," + ssid + "," + wachtwoord + "\n")

            ok, antwoord = lees_antwoord(conn)

            if ok:
                klaar(True, antwoord)
            else:
                klaar(False, antwoord)
    except Exception as e: # pico niet in de buurt, bt jank, whatever
        klaar(False, str(e))


def start():
    global bezig

    if bezig:
        return

    naam_waarde = naam.get().strip()
    ssid_waarde = ssid.get().strip()
    wachtwoord_waarde = wachtwoord.get()

    if not naam_waarde or not ssid_waarde or not wachtwoord_waarde:
        messagebox.showwarning("mis", "vul alles in")
        return

    if "\n" in ssid_waarde or "\n" in wachtwoord_waarde:
        messagebox.showwarning("mis", "geen enter in de gegevens")
        return

    bezig = True
    knop.configure(state="disabled")
    status.configure(text="bezig...")
    voeg_toe("[GUI] start onboarding")

    thread = threading.Thread(target=onboarden, args=(naam_waarde, ssid_waarde, wachtwoord_waarde), daemon=True)
    thread.start()


def voeg_toe(tekst): # textbox is normaal read-only
    log_box.configure(state="normal")
    log_box.insert("end", tekst + "\n")
    log_box.see("end")
    log_box.configure(state="disabled")


def verwerk(): # haal berichten uit de queue op de tk thread
    global bezig

    while True:
        try:
            soort, data = berichten.get_nowait()
        except queue.Empty:
            break

        if soort == "log":
            voeg_toe(data)
        else:
            ok, tekst = data
            bezig = False
            knop.configure(state="normal")

            if ok:
                status.configure(text="gelukt, pico ip " + tekst)
                wachtwoord.set("") # wachtwoord uit het venster
                messagebox.showinfo("klaar", "pico zit op wifi, ip " + tekst)
            else:
                status.configure(text="mislukt")
                messagebox.showerror("mislukt", tekst)

    root.after(100, verwerk)


def sluiten():
    if bezig and not messagebox.askyesno("bezig", "onboarding is nog bezig, toch stoppen?"):
        return

    root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Pico wifi onboarding")
    root.geometry("560x420")
    root.minsize(480, 360)

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(3, weight=1)

    naam = tk.StringVar(value=PICO_NAAM)
    ssid = tk.StringVar(value="Espers Datacenter")
    wachtwoord = tk.StringVar()

    ttk.Label(frame, text="Pico naam").grid(row=0, column=0, sticky="w", pady=3)
    ttk.Entry(frame, textvariable=naam).grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)

    ttk.Label(frame, text="SSID").grid(row=1, column=0, sticky="w", pady=3)
    ttk.Entry(frame, textvariable=ssid).grid(row=1, column=1, columnspan=2, sticky="ew", pady=3)

    ttk.Label(frame, text="Wachtwoord").grid(row=2, column=0, sticky="w", pady=3)
    ttk.Entry(frame, textvariable=wachtwoord, show="*").grid(row=2, column=1, columnspan=2, sticky="ew", pady=3)

    log_box = tk.Text(frame, height=12, state="disabled", wrap="word")
    log_box.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(10, 0))

    scroll = ttk.Scrollbar(frame, command=log_box.yview)
    scroll.grid(row=3, column=2, sticky="ns", pady=(10, 0))
    log_box.configure(yscrollcommand=scroll.set)

    knop = ttk.Button(frame, text="Onboarden", command=start)
    knop.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))

    status = ttk.Label(frame, text="pico moet in setup mode staan (bluetooth, 5 min)")
    status.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))

    root.protocol("WM_DELETE_WINDOW", sluiten)
    root.after(100, verwerk)
    root.mainloop()
