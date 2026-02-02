class Song:
    def __init__ (self , name):
        self.name = name
        self.previous = None
        self.next = None


class MusicPlayer:

    def __init__ (self):
        self.head = None
        self.current = None
    

    def add_song(self , name):
        new_song = Song(name)
        if self.head is None:
            self.head = new_song
            self.current = new_song
        else:
            temp = self.head
            while temp.next:
                temp = temp.next
            temp.next = new_song
            new_song.previous = temp

    def play(self):
        if self.current:
            print(f"Playing: {self.current.name}")
        else:
            print("No song is currently selected.")

    def play_next(self):
        if self.current and self.current.next:
            self.current = self.current.next
            self.play()
        else:
            print("No next song available.")


    def play_previous(self):
        if self.current and self.current.previous:
            self.current = self.current.previous
            self.play()
        else:
            print("No previous song available.")

    def next_song(self):
        if self.current and self.current.next:
            self.current = self.current.next

    def previous_song(self):
        if self.current and self.current.previous:
            self.current = self.current.previous

    def search_song(self, name):
        """Search for a song by name"""
        temp = self.head
        while temp:
            if name.lower() in temp.name.lower():
                self.current = temp
                return True
            temp = temp.next
        return False


Player = MusicPlayer()
Player.add_song("Song 1")
Player.add_song("Song 2")
Player.add_song("Song 3")
Player.play()
           


        
