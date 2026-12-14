"""Local expert review UI. No network access, no automatic approvals."""
import argparse
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from PIL import Image, ImageTk, ImageOps
from review_workspace import read_rows, write_new, validate_row, LABELS, REQUIRED

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="ml/data")
    p.add_argument("--review",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    if Path(args.output).exists():
        raise FileExistsError("Choose a new output file; existing decisions are preserved")
    rows=read_rows(args.review)
    if not rows:
        raise ValueError("No candidate rows")
    win=tk.Tk()
    win.title("MundaWise • Local dataset review")
    win.geometry("1100x740")
    win.columnconfigure(0,weight=1)
    win.columnconfigure(1,weight=1)
    win.rowconfigure(1,weight=1)
    status=tk.StringVar()
    tk.Label(win,textvariable=status,font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=2,pady=8)
    preview=tk.Label(win,text="No image",bg="#edf4eb")
    preview.grid(row=1,column=0,sticky="nsew",padx=12,pady=8)
    form=ttk.Frame(win,padding=12)
    form.grid(row=1,column=1,sticky="nsew")
    form.columnconfigure(1,weight=1)
    fields=("proposed_label",)+REQUIRED+("review_status",)
    values={}
    options={"proposed_label":LABELS,"split":["train","validation","test"],
             "field_image":["true","false"],"consent_status":["PUBLIC_LICENSE_REVIEWED","EXPLICIT_CONSENT_RECORDED"],
             "review_status":["PENDING","APPROVED","REJECTED"]}
    for i,key in enumerate(fields):
        ttk.Label(form,text=key.replace("_"," ").title()).grid(row=i,column=0,sticky="w",pady=4)
        v=tk.StringVar(); values[key]=v
        w=ttk.Combobox(form,textvariable=v,values=options[key],state="readonly") if key in options else ttk.Entry(form,textvariable=v)
        w.grid(row=i,column=1,sticky="ew",pady=4)
    index=0
    saved=False
    def show():
        row=rows[index]
        status.set(f"{index+1}/{len(rows)} | {row['source_key']} | {row['original_label']} | upstream split: {row['original_split']}")
        for k,v in values.items(): v.set(row[k])
        preview.configure(image="",text="Image unavailable")
        preview.image=None
        try:
            path=validate_row(dict(row,review_status="PENDING"),args.root)
            with Image.open(path) as im:
                if im.width*im.height>30_000_000: raise ValueError("Image exceeds preview pixel limit")
                im=ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((510,510))
                preview.image=ImageTk.PhotoImage(im)
                preview.configure(image=preview.image,text="")
        except Exception as exc:
            preview.configure(text=str(exc))
    def record():
        nonlocal saved
        candidate=dict(rows[index],**{k:v.get().strip() for k,v in values.items()})
        if candidate["review_status"]=="APPROVED":
            validate_row(candidate,args.root)
            # Approval is a human assertion; the UI does not certify agronomy or rights.
        rows[index]=candidate
        saved=False
    def move(delta):
        nonlocal index
        try:
            record()
            index=max(0,min(len(rows)-1,index+delta)); show()
        except Exception as exc: messagebox.showerror("Review incomplete",str(exc))
    def save():
        nonlocal saved
        try:
            record()
            write_new(args.output,rows)
            saved=True
            messagebox.showinfo("Saved",f"Saved {args.output}. Reopen this file with a new output path for further edits.")
            win.destroy()
        except Exception as exc: messagebox.showerror("Not saved",str(exc))
    def close():
        if saved or messagebox.askyesno("Exit","Discard unsaved changes?"):
            win.destroy()
    footer=ttk.Frame(win,padding=12); footer.grid(row=2,column=0,columnspan=2)
    ttk.Button(footer,text="Previous",command=lambda:move(-1)).pack(side="left",padx=5)
    ttk.Button(footer,text="Next",command=lambda:move(1)).pack(side="left",padx=5)
    ttk.Button(footer,text="Save review and close",command=save).pack(side="left",padx=5)
    win.protocol("WM_DELETE_WINDOW",close)
    show();win.mainloop()
if __name__=="__main__":
    main()
