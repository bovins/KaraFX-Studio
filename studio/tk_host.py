"""Offline Windows host for machines without the optional Qt runtime."""
import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser, simpledialog
from PIL import ImageTk
from .editor import Editor


class Window:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title('KaraFX Studio 0.2   ·   歌词特效工作室')
        w,h=r.winfo_screenwidth(),r.winfo_screenheight()
        r.geometry(f'{min(1440,w-24)}x{min(900,h-90)}')
        r.minsize(1050,675)
        r.configure(bg='#101116')
        self.canvas = tk.Canvas(r,highlightthickness=0,background='#101116',takefocus=True)
        self.canvas.pack(fill='both',expand=True)
        self.item=self.canvas.create_image(0,0,anchor='nw')
        self.editor=e=Editor(self)
        self.canvas.bind('<Configure>',self.resize)
        self.canvas.bind('<ButtonPress-1>',lambda ev:self.press(ev))
        self.canvas.bind('<Double-Button-1>',lambda ev:self.press(ev,True))
        self.canvas.bind('<B1-Motion>',lambda ev:e.drag(ev.x))
        self.canvas.bind('<ButtonRelease-1>',lambda ev:self.call(e.drag,ev.x,True))
        self.canvas.bind('<MouseWheel>',lambda ev:e.wheel(-3 if ev.delta>0 else 3))
        self.canvas.bind('<Motion>',self.motion)
        r.bind('<KeyPress>',self.keys)
        r.protocol('WM_DELETE_WINDOW',self.quit)
        self.canvas.focus_set()
        self.photo=None
        self.tick()

    def resize(self,ev):
        self.editor.width=max(1050,ev.width)
        self.editor.height=max(675,ev.height)
        self.editor.redraw=True

    def motion(self,ev):
        hot=any(a<=ev.x<=b and y<=ev.y<=z for (a,y,b,z),_,_ in self.editor.widgets)
        self.canvas.configure(cursor='hand2' if hot else '')

    def press(self,ev,double=False):
        self.call(self.editor.click,ev.x,ev.y,ev.state&4,ev.state&1,double)

    def keys(self,ev):
        key=ev.keysym.lower()
        if ev.state&4:
            key='ctrl+'+('shift+' if ev.state&1 else '')+key
        self.call(self.editor.key,key)

    def tick(self):
        im=self.editor.tick()
        if im is not None:
            self.photo=ImageTk.PhotoImage(im)
            self.canvas.itemconfigure(self.item,image=self.photo)
        self.root.after(12 if self.editor.preview.playing else 30,self.tick)

    def call(self,fn,*args):
        try:
            fn(*args)
        except Exception as ex:
            messagebox.showerror('KaraFX Studio',str(ex),parent=self.root)

    def quit(self):
        if self.editor.can_close():
            self.editor.close()
            self.root.destroy()

    def confirm(self,title,text):
        return messagebox.askyesno(title,text,parent=self.root,default='no')

    def info(self,title,text):
        messagebox.showinfo(title,text,parent=self.root)

    def text(self,title,text,value):
        return simpledialog.askstring(title,text,initialvalue=value,parent=self.root)

    def color(self,old):
        return colorchooser.askcolor(old,parent=self.root)[1]

    def clipboard(self,value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.root.update_idletasks()

    def open(self,title,types):
        return filedialog.askopenfilename(title=title,filetypes=[('适用文件',tuple(types.split()))],parent=self.root)

    def save(self,title,name,ext):
        return filedialog.asksaveasfilename(title=title,initialfile=name,defaultextension=ext,
                                            filetypes=[('目标文件','*'+ext)],parent=self.root)

    def menu(self,entries):
        menu=tk.Menu(self.root,tearoff=False,bg='#282932',fg='white',activebackground='#634fb1',
                     font=('Microsoft YaHei',10))
        for label,fn in entries:
            menu.add_command(label=label,command=lambda fn=fn:self.call(fn))
        menu.tk_popup(self.root.winfo_pointerx(),self.root.winfo_pointery())

    def run(self):
        self.root.mainloop()
