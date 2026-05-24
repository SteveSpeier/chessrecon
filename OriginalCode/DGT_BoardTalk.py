import asyncio
import pyee
import serial
import time
#import os
import binascii
import chess
import keyboard

###
# Support for DGT smart board...
#
# The DGT_2_Board class operates on the raw board data returned by the
# DGT_SEND_BRD/DGT_BOARD_DUMP command and response messages.
# *NOTE* The DGT board class does *not* care about piece placement in
# regards to board orientation...
#
# Tidbits here:
# The protocol for DGT smart boards is USB 2.0 and therefore half duplex...

########################################################################

class BoardTalkExc(Exception):
    def __init__(self, Message, Code = None):
        super().__init__(Message)
        self.Code = Code

########################################################################

MESSAGE_BIT = 0x80

DGT_SEND_RESET = 0x40
DGT_SEND_PIECE_ARRAY = 0x41
DGT_SEND_BRD = 0x42
DGT_SEND_UPDATE_BRD = 0x44
DGT_SEND_UPDATE_NICE = 0x4B
DGT_RETURN_SERIALNR = 0x45
DGT_RETURN_LONG_SERIALNR = 0x55
DGT_SEND_BATTERY_STATUS = 0x4C
DGT_SEND_VERSION = 0x4D

DGT_FONE = 0x00
DGT_BOARD_DUMP = 0x06
DGT_BWTIME = 0x0D
DGT_FIELD_UPDATE = 0x0E
DGT_EE_MOVES = 0x0F
DGT_BUSADRES = 0x10
DGT_SERIALNR = 0x11
DGT_LONG_SERIALNR = 0x22
DGT_TRADEMARK = 0x12
DGT_VERSION = 0x13
DGT_BOARD_DUMP_50B = 0x14
DGT_BOARD_DUMP_50W = 0x15
DGT_BATTERY_STATUS = 0x20
DGT_LONG_SERIALNR = 0x22

PIECE_TO_CHAR = {
    0x01: "P",
    0x02: "R",
    0x03: "N",
    0x04: "B",
    0x05: "K",
    0x06: "Q",
    0x07: "p",
    0x08: "r",
    0x09: "n",
    0x0a: "b",
    0x0b: "k",
    0x0c: "q",
}

class DGT_2_Board:
    """ An object derived from a raw board position from a DGT board... """
    
    def __init__(self, DGT_Board = None):
        self.__Set_DGT_Board(DGT_Board)

    def __Set_DGT_Board(self, DGT_Board):
        """ Simple verification and a null default if invalid... """
        if DGT_Board != None:
            UseFlag = (type(DGT_Board) is bytes and
                       len(DGT_Board) == 64)
            if UseFlag:
                for c in DGT_Board:
                    if c > 12:
                        UseFlag = False
                        break
        else:
            UseFlag = False

        self.TimeStamp = time.time()
        if UseFlag:
            self.DGT_Board = DGT_Board
        else:
            self.DGT_Board = bytes(0x00 for _ in range(64))
        self.CRC = binascii.crc32(self.DGT_Board)

    def TextDisplay(self):
        """ Allows a simple text display of a raw DGT board... """
        Board = ""
            
        for index, c in enumerate(self.DGT_Board):
            if c:
                Board += PIECE_TO_CHAR[c]
            else:
                Board += "."

            if (index + 1) % 8 == 0:
                Board += "\n"

        return Board

    def CRC_ID(self):
        return self.CRC

    def TimeStamp_ID(self):
        return self.TimeStamp

########################################################################

class DGT_Game:
    """ Records a game by keeping an unabridged list of raw DGT board positions...
        Also maintains a FEN position and byte board of FEN positions
        for comparison... """
    
    def __init__(self, DGT_Board = None, BoardFlip = None):
        """ First DGT board is special- sets Board orientation and BoardList... """
        TempBoard = DGT_2_Board(DGT_Board)
        
        if type(BoardFlip) is bool:
            self.FlipFlag = BoardFlip
        else:
            WhiteKingLocation = TempBoard.DGT_Board.find(5)
            self.FlipFlag = WhiteKingLocation < 8
            
        if self.FlipFlag:
            TempBoard.DGT_Board = TempBoard.DGT_Board[::-1]

        SetupBoard = DGT_2_Board(TempBoard.DGT_Board)
        SetupBoard.FEN_Board = DGT_Game.FEN(SetupBoard.DGT_Board)
        SetupBoard.ByteBoard = DGT_Game.FEN_2_ByteBoard(SetupBoard.FEN_Board)
        
        self.BoardList = [SetupBoard,]

    def FullBoard(self, DGT_Board):
        """ All following DGT board positions- Only changes make BoardList... """
        if self.FlipFlag:
            DGT_Board = DGT_Board[::-1]
            
        NewBoard = DGT_2_Board(DGT_Board)
        if NewBoard.CRC != self.BoardList[len(self.BoardList) - 1].CRC:
            NewBoard.FEN_Board = DGT_Game.FEN(NewBoard.DGT_Board)
            NewBoard.ByteBoard = DGT_Game.FEN_2_ByteBoard(NewBoard.FEN_Board)
            
            self.BoardList.append(NewBoard)
            
    @staticmethod
    def FEN(DGT_Board):
        """ FEN from a raw DGT board... """
        fen = []
        empty = 0
        for index, c in enumerate(DGT_Board):
            if not c:
                empty += 1

            if empty > 0 and (c or (index + 1) % 8 == 0):
                fen.append(str(empty))
                empty = 0

            if c:
                fen.append(PIECE_TO_CHAR[c])

            if (index + 1) % 8 == 0 and index < 63:
                fen.append("/")

        return "".join(fen)

    @staticmethod
    def FEN_2_ByteBoard(FEN):
        """ FEN into a byte board... """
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
            raise BoardTalkExc("Not a valid FEN position- 8 ranks not detected.", 0)

        ByteBoard = bytearray()
        EmptyRank = b"........"
        for Rank in Ranks:
            for c in Rank:
                if c.isdigit():
                    ByteBoard += EmptyRank[:int(c)]
                else:
                    ByteBoard += bytearray(c, "utf-8")

        if len(ByteBoard) != 64:
            raise BoardTalkExc("Not a valid FEN position- 64 squares not detected.", 0)

        return ByteBoard
    
    @staticmethod
    def FEN_2_Display(FEN):
        """ Text display of a FEN... """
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
            raise BoardTalkExc("Not a valid FEN position- 8 ranks not detected.", 0)

        StrBoard = ""
        EmptyRank = "........"
        for Rank in Ranks:
            for c in Rank:
                if c.isdigit():
                    StrBoard += EmptyRank[:int(c)]
                else:
                    StrBoard += c
                    
            StrBoard += "\n"

        if len(StrBoard) != 64 + 8:
            raise BoardTalkExc("Not a valid FEN position- 64 squares not detected.", 0)

        return StrBoard
    
    @staticmethod
    def Index_2_Algerbriac(Index):
        if Index < 0 or Index >= 64:
            raise BoardTalkExc("Not a valid board index 0..63.", 0)
    
        Rank = "87654321"[Index // 8]
        File = "abcdefgh"[Index % 8]
        
        return File + Rank
    
    @staticmethod
    def Algerbriac_2_Index(Square):
        if len(Square) != 2:
            raise BoardTalkExc("Not a valid algebriac square address- not length of 2.", 0)
        
        Str = Square.lower()
        File = "abcdefgh".find(Str[0])
        Rank = "87654321".find(Str[1]) * 8
        if File < 0 or Rank < 0:
            raise BoardTalkExc("Not a valid algebriac square address-"
                               "invalid file or rank designator.", 0)

        return Rank + File
        
########################################################################

class DGT_ReEnact:
    """ Recreate, validate and provide info from a given DGT_Game object...
        This is mostly a forward scan attempt build a move list
        beginning to end... """

    def __init__(self, Game):
        self.BuildBoard = chess.Board()
        self.Game = Game
        if self.BuildBoard.board_fen() != Game.BoardList[0].FEN_Board:
            raise BoardTalkExc("Start positions are not in synch.", 0)

        self.CurrentBoardIndex = 0
        self.MoveList = [(0, None, self.BuildBoard.fen(),),]
        self.BoardTotalCount = len(Game.BoardList)
        self.BackWashList = []

    def ParseMoves(self):
        State = 0
        while State != 99:
            if State == 0:
                if self.CurrentBoardIndex >= self.BoardTotalCount - 1:
                    State = 99
                    continue
                    
                LegalMoveList = []
                for Next in self.BuildBoard.legal_moves:
                    LegalMoveList.append(Next.uci())
                    
                BoardDiffSet = []
                for Index in range(self.CurrentBoardIndex + 1, self.BoardTotalCount):
                    BoardDiffSet.append(DGT_ReEnact.ByteBoardDiff(self.Game.BoardList[self.CurrentBoardIndex],
                                                                  self.Game.BoardList[Index]))

                BoardDecipherSet = []
                for DiffList in BoardDiffSet:
                    BoardDecipherSet.append(DGT_ReEnact.DecipherDiffList(DiffList))

                for Index, DecipherInfo in enumerate(BoardDecipherSet):
                    if DecipherInfo == None:
                        continue

                    Move = DecipherInfo[2]
                    if Move not in LegalMoveList:
                        BoardDecipherSet[Index] = None

                State = 10
                for DecipherInfo in BoardDecipherSet:
                    if DecipherInfo == None:
                        continue

                    State = 5
                    break
                
            elif State == 5:
                MoveIndexSet = []
                for Index, DecipherInfo in reversed(list(enumerate(BoardDecipherSet))):
                    if DecipherInfo != None:
                        MoveIndexSet.append(Index)

                State = 15
                for NextIndex in MoveIndexSet:
                    Move = BoardDecipherSet[NextIndex][2]

                    BoardMove = chess.Move.from_uci(Move)
                    self.BuildBoard.push(BoardMove)

                    FullIndex = NextIndex + self.CurrentBoardIndex + 1
                    if self.BuildBoard.board_fen() == self.Game.BoardList[FullIndex].FEN_Board:
                        print("Nice!!!")
                        self.MoveList.append((FullIndex, Move, self.BuildBoard.fen()),)
                        self.CurrentBoardIndex = FullIndex
                        State = 0
                        break
                    else:
                        print("Shitty Doo---")
                        print(self.BuildBoard.board_fen())
                        print(self.Game.BoardList[FullIndex].FEN_Board)
                        self.BuildBoard.pop()
                
            elif State == 10:
                print("No legal moves in position...")
                return State
                
            elif State == 15:
                print("Could not get internal chessboard to synch...")
                return State
                
            else:
                print("Unknown state error...")
                return State
            
        return State

    def AttemptBacktrack(self):
        for BoardIndex in range(self.CurrentBoardIndex + 1, self.BoardTotalCount):
            BoardCRC = self.Game.BoardList[BoardIndex].CRC_ID()

            MoveListLen = len(self.MoveList)
            for MoveIndex in reversed(range(MoveListLen - 1)):
                MoveBoard = self.Game.BoardList[self.MoveList[MoveIndex][0]]
                BackwardCRC = MoveBoard.CRC_ID()
                if BoardCRC == BackwardCRC:
                    BackWashMoves = self.MoveList[MoveIndex + 1:]
                    NewMoveList = self.MoveList[:MoveIndex + 1]

                    UndoMoves = []
                    for Dummy in BackWashMoves:
                        UndoMoves.insert(0, self.BuildBoard.pop())
                        
                    if self.BuildBoard.board_fen() == MoveBoard.FEN_Board:
                        self.BackWashList.append(self.MoveList)
                        self.MoveList = NewMoveList
                        self.CurrentBoardIndex = BoardIndex
                        return True
                    
                    else:
                        print("Failed backtrack - could not get internal chessboard to synch...")
                        for ReDo in UndoMoves:
                            self.BuildBoard.push(ReDo)
                        return False
                    
        return False
                        
    @staticmethod
    def ByteBoardDiff(SrcDGT_Board, DstDGT_Board):
        DiffList = []
    
        for Index, FromC in enumerate(SrcDGT_Board.ByteBoard):
            ToC = DstDGT_Board.ByteBoard[Index]
            if FromC != ToC:
                Location = DGT_Game.Index_2_Algerbriac(Index)
                DiffList.append((FromC, ToC, (Index, Location)))

        return DiffList

    @staticmethod
    def DecipherDiffList(DiffList):
        TotalDiffs = len(DiffList)
        if TotalDiffs < 2 or TotalDiffs > 4:
            return None

        WhitePieceSet = b"KQRBNP"
        BlackPieceSet = b"kqrbnp"
    
        FromMovePieces = {}
        ToMovePieces = {}
        for FromC, ToC, Square in DiffList:
            if ToC in WhitePieceSet + BlackPieceSet:
                if ToC in ToMovePieces:
                    return None
                ToMovePieces[ToC] = (FromC, Square)
            
                if ToC in WhitePieceSet:
                    PieceSet = WhitePieceSet
                else:
                    PieceSet = BlackPieceSet
                if FromC in PieceSet:
                    return None

            if FromC in WhitePieceSet + BlackPieceSet:
                if FromC in FromMovePieces:
                    return None
                FromMovePieces[FromC] = (ToC, Square)

        ToMovePiecesCount = len(ToMovePieces)
        FromMovePiecesCount = len(FromMovePieces)
        if ToMovePiecesCount == 0 or FromMovePiecesCount == 0:
            return None
    
        if ToMovePiecesCount == 1:
            ToMovePiece = list(ToMovePieces)[0]
            ToMoveInfo = ToMovePieces[ToMovePiece]

            if ToMovePiece in FromMovePieces:
                FromMovePiece = ToMovePiece
                FromMoveInfo = FromMovePieces[FromMovePiece]
                MoveString = FromMoveInfo[1][1] + ToMoveInfo[1][1]

            else:
                FromMovePiece = b'P'[0]
                if ToMovePiece in BlackPieceSet:
                    FromMovePiece = b'p'[0]
                if FromMovePiece not in FromMovePieces:
                    return None
            
                FromMoveInfo = FromMovePieces[FromMovePiece]
                MoveString = (FromMoveInfo[1][1] + ToMoveInfo[1][1]
                              + chr(ToMovePiece).lower())

            return ((FromMovePiece, FromMoveInfo),
                    (ToMovePiece, ToMoveInfo),
                    MoveString)
    
        elif ToMovePiecesCount == 2:
            To1, To2 = list(ToMovePieces)
            Color = chr(To1).isupper()
            if Color:
                King = b'K'[0]
                Rook = b'R'[0]
            else:
                King = b'k'[0]
                Rook = b'r'[0]
            
            if Color ^ chr(To2).isupper():
                return None
            if King not in ToMovePieces or Rook not in ToMovePieces:
                return None
            if King not in FromMovePieces or Rook not in FromMovePieces:
                return None
            
            ToMoveInfo = ToMovePieces[King]
            FromMoveInfo = FromMovePieces[King]
            MoveString = FromMoveInfo[1][1] + ToMoveInfo[1][1]
    
            return ((King, FromMoveInfo),
                    (King, ToMoveInfo),
                    MoveString)
        else:
            return None

########################################################################
########################################################################
########################################################################

class Connection(pyee.EventEmitter):
    """
    Manages a DGT board connection-
        AsyncLoop is an asyncio event loop...
        PortList is a list connection entities-
        the first successful match will be used...
    """
    def __init__(self, AsyncLoop, PortList, PortLock = False):
        super().__init__()

def ConnectBoard(Port = "COM3"):
    Portal = serial.Serial(Port)
    #Portal.baudrate = 9600
    #Portal.stopbits = serial.STOPBITS_ONE
    #Portal.parity = serial.PARITY_NONE
    #Portal.bytesize = serial.EIGHTBITS
    #Portal.timeout = 0
    #Portal.write_timeout = 0
    #Portal.writeTimeout = 0

    #Portal.close()
    #Portal.open()

    return Portal

def MainEvent(PortList):
    AsyncLoop = asyncio.get_event_loop()

    # Run the event loop.
    print("Running event loop...")
    try:
        AsyncLoop.run_forever()
    except KeyboardInterrupt:
        pass
    finally:
        Pending = asyncio.Task.all_tasks(AsyncLoop)
        AsyncLoop.run_until_complete(asyncio.gather(*Pending))
        AsyncLoop.close()

def GetBoard(Portal):
    Portal.write(bytearray([DGT_SEND_BRD]))
    Portal.flush()
    time.sleep(0.1)
    #BoardMsg = BoardPortal.read(200)
    BoardMsg = BoardPortal.read_all()
    return BoardMsg[3:]
        
if __name__ == "__main__":
    print("Hello World")

    # Collect a game - press esc to stop...
    BoardPortal = ConnectBoard()
    InitialBoard = GetBoard(BoardPortal)
    #print(InitialBoard)
    Game = DGT_Game(InitialBoard)

    I = 0        
    while True:
        if keyboard.is_pressed('esc'):
            break
        NextBoard = GetBoard(BoardPortal)
        #print(NextBoard)
        Game.FullBoard(NextBoard)
        I += 1
        print(I)

    for Index, Board in enumerate(Game.BoardList):
        print("\nBoard position:\n{0:s}\n{1:s}\n"
              "Index: {2:g}\n"
              "CRC ID: {3:X}\n"
              "Timestamp: {4:f}\n".format(Board.TextDisplay(),
                                          Board.FEN_Board,
                                          Index,
                                          Board.CRC_ID(),
                                          Board.TimeStamp_ID()))

    # Now try to reconstruct moves of the game...
    Recon = DGT_ReEnact(Game)
    while True:
        State = Recon.ParseMoves()
        print(State)
        if State == 99:
            break

        Result = Recon.AttemptBacktrack()
        print(Result)
        if Result == False:
            break

    import FEN_Display
    app = FEN_Display.ChessBoard()
    for BoardIndex, Move, FEN in Recon.MoveList:
        time.sleep(1.0)
        app.DisplayFEN(FEN)
        app.DisplayUpdate()
        print(Move)

    app.LoadMoveList(Recon.MoveList)
    app.mainloop
    
    ####################################################################

    """ToPlay = ("d2d4", "c7c5", "d4d5", "e7e5", "d5e6")
    Board = chess.Board()
    for Next in ToPlay:
        NextMove = chess.Move.from_uci(Next)
        print(NextMove in Board.legal_moves)
        Board.push(NextMove)
        print(Board.board_fen())
        print(DGT_Game.FEN_2_Display(Board.board_fen()))

    # Get all legal moves...
    MoveList = []
    for Next in Board.legal_moves:
        MoveList.append(Next.uci())"""

    """RetroBoard = chess.Board()
    RetroFEN = RetroBoard.board_fen()
    RetroFullFEN = RetroBoard.fen()
    a=Game.BoardList[0].ByteBoard
    e=ByteBoardDiff(RetroBoard, a)

    Nf3 = chess.Move.from_uci("g1f3")
    print(Nf3)
    RetroBoard.push(Nf3)
    print(RetroBoard.board_fen())
    RetroBoard.pop()
    print(RetroBoard.board_fen())

    Newby = DGT_ReEnact(Game)

    #MainEvent(0)"""

    """
import FEN_Display
app = FEN_Display.ChessBoard()
app.DisplayByteBoard(Recon.Game.BoardList[10].ByteBoard)
app.DisplayFEN(Recon.MoveList[1][2])
    """
    
    

