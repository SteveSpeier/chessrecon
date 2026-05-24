import tkinter as tk
from tkinter import messagebox

# Unicode chess symbols
FEN_Pieces = {
    "K" : "\u2654",
    "Q" : "\u2655",
    "R" : "\u2656",
    "B" : "\u2657",
    "N" : "\u2658",
    "P" : "\u2659",
    "k" : "\u265A",
    "q" : "\u265B",
    "r" : "\u265C",
    "b" : "\u265D",
    "n" : "\u265E",
    "p" : "\u265F",
    "." : " ",
    " " : " "
}

Byte_Pieces = {
    b"K"[0] : "\u2654",
    b"Q"[0] : "\u2655",
    b"R"[0] : "\u2656",
    b"B"[0] : "\u2657",
    b"N"[0] : "\u2658",
    b"P"[0] : "\u2659",
    b"k"[0] : "\u265A",
    b"q"[0] : "\u265B",
    b"r"[0] : "\u265C",
    b"b"[0] : "\u265D",
    b"n"[0] : "\u265E",
    b"p"[0] : "\u265F",
    b"."[0] : " ",
    b" "[0] : " "
}

# Initial chessboard setup
START_POSITION = [
    ["r", "n", "b", "q", "k", "b", "n", "r"],
    ["p"] * 8,
    [" "] * 8,
    [" "] * 8,
    [" "] * 8,
    [" "] * 8,
    ["P"] * 8,
    ["R", "N", "B", "Q", "K", "B", "N", "R"]
]

class ChessBoard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chess Board - Tkinter")
        self.geometry("810x810")
        #self.geometry("640x640")
        #self.geometry("512x512")
        #self.geometry("448x448")
        #self.geometry("384x384")
        self.resizable(False, False)

        self.buttons = [[None for _ in range(8)] for _ in range(8)]
        self.create_board()

    def create_board(self):
        for row in range(8):
            for col in range(8):
                #color = "#EEEED2" if (row + col) % 2 == 0 else "#769656"
                #color = "#BBBBBB" if (row + col) % 2 == 0 else "#107010"
                color = "#EEEEE2" if (row + col) % 2 == 0 else "#46A646"
                piece = START_POSITION[row][col]
                text = FEN_Pieces[piece]

                btn = tk.Button(
                    self,
                    text=text,
                    font=("Arial", 48),
                    bg=color,
                    fg="black",
                    width=2,
                    height=1,
                    command=lambda r=row, c=col: self.on_square_click(r, c)
                )
                btn.grid(row=row, column=col, sticky="nsew")
                self.buttons[row][col] = btn

        # Make all rows and columns expand equally
        for i in range(8):
            self.grid_rowconfigure(i, weight=1)
            self.grid_columnconfigure(i, weight=1)

        # Controls...
        self.MoveList = None
        self.MoveListIndex = 0

        self.BackBtn = tk.Button(self, text = "<", font=("Arial", 18),
                                 width = 3, height = 1,
                                 command = self.PrevMove)
        self.BackBtn.grid(row = 8, column = 0)
        
        self.ForwardBtn = tk.Button(self, text = ">", font=("Arial", 18),
                                    width = 3, height = 1,
                                    command = self.NextMove)
        self.ForwardBtn.grid(row = 8, column = 1)
        
        self.FEN_Entry = tk.Entry(self, width = 92,
                                  font = ("Arial", 8),
                                  justify = tk.CENTER)
        self.FEN_Entry.grid(row = 8, column = 2, columnspan = 6)

        self.Slider = tk.Scale(self, from_ = 1, to = 100, orient = "vertical",
                               length = 500, tickinterval = 10, resolution = 1,
                               command = self.SliderPosition)
        self.Slider.grid(row = 0, column = 8, rowspan = 8)

    def PrevMove(self):
        if self.MoveList == None or self.MoveListIndex <= 0:
            return

        self.MoveListIndex -= 1
        self.Slider.set(self.MoveListIndex + 1)
        
        FEN = self.MoveList[self.MoveListIndex][2]
        self.FEN_Entry.delete(0, tk.END)
        self.FEN_Entry.insert(0, FEN)
        self.DisplayFEN(FEN)

    def NextMove(self):
        if self.MoveList == None or self.MoveListIndex >= len(self.MoveList) - 1:
            return

        self.MoveListIndex += 1
        self.Slider.set(self.MoveListIndex + 1)
        
        FEN = self.MoveList[self.MoveListIndex][2]
        self.FEN_Entry.delete(0, tk.END)
        self.FEN_Entry.insert(0, FEN)
        self.DisplayFEN(FEN)

    def SliderPosition(self, StrValue):
        Value = int(StrValue)
        if self.MoveList == None or Value > len(self.MoveList):
            return
        
        self.MoveListIndex = Value - 1
        
        FEN = self.MoveList[self.MoveListIndex][2]
        self.FEN_Entry.delete(0, tk.END)
        self.FEN_Entry.insert(0, FEN)
        self.DisplayFEN(FEN)

    def LoadMoveList(self, MoveList):
        self.MoveList = MoveList
        self.MoveListIndex = 0
        self.Slider.config(to = len(self.MoveList))
        self.Slider.set(self.MoveListIndex + 1)

        FEN = self.MoveList[self.MoveListIndex][2]
        self.FEN_Entry.delete(0, tk.END)
        self.FEN_Entry.insert(0, FEN)
        self.DisplayFEN(FEN)

    def ClearMoveList(self):
        self.MoveList = None
        self.MoveListIndex = 0
        self.Slider.set(self.MoveListIndex + 1)
        self.FEN_Entry.delete(0, tk.END)

    def on_square_click(self, row, col):
        piece = START_POSITION[row][col]
        if piece:
            messagebox.showinfo("Square Clicked", f"Square ({row+1}, {col+1}) contains: {piece}")
        else:
            messagebox.showinfo("Square Clicked", f"Square ({row+1}, {col+1}) is empty.")

    def DisplayByteBoard(self, ByteBoard):
        Index = 0
        for row in range(8):
            for col in range(8):
                newtext = BytePieces[ByteBoard[Index]]
                Index += 1
                self.buttons[row][col].config(text = newtext)

    def DisplayFEN(self, FEN):
        StrBoard = ChessBoard.FEN_2_Str(FEN)
        if StrBoard != None:
            Index = 0
            for row in range(8):
                for col in range(8):
                    newtext = FEN_Pieces[StrBoard[Index]]
                    Index += 1
                    self.buttons[row][col].config(text = newtext)

    def DisplayUpdate(self):
        self.update()
        
    @staticmethod
    def FEN_2_Str(FEN):
        EndOfBoard = FEN.find(" ")
        if EndOfBoard >= 0:
            Board = FEN[:EndOfBoard]
        else:
            Board = FEN

        Ranks = []
        Flag = True

        while(Flag):
            RankEnd = Board.find("/")
            Flag = RankEnd >= 0
            if Flag:
                if RankEnd == 0:
                    Flag = False
                    continue
                    
                Ranks.append(Board[:RankEnd])
                Board = Board[RankEnd + 1:]
                
            else:
                if len(Board) > 0:
                    Ranks.append(Board)

        if len(Ranks) != 8:
            return None

        StrBoard = ""
        EmptyRank = "........"
        for Rank in Ranks:
            for c in Rank:
                if c.isdigit():
                    StrBoard += EmptyRank[:int(c)]
                else:
                    StrBoard += c

        if len(StrBoard) != 64:
            return None

        return StrBoard

if __name__ == "__main__":
    app = ChessBoard()
    #app.mainloop()
