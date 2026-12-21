; Simon Says - Intel 8086 Authoritative Game Engine (ESA 86/88-3)
; Assemble: nasm -f bin simon.asm -o simon.bin  |  Load/Run: G 0000:2500
; Serial: DUART Ch.A (9600 8N2)  |  PC->8086: S, P, T, H, 0..3
; 8086->PC (CR LF): R<L><V><seq>, Y<L><V>, K<L><V>, W<L><V>, G<L><V>, H<L><V>

bits 16
cpu 8086
org 2500h

DUART_SR    equ 0FFA2h      ; DUART Ch.A status (bit 0=RxRDY, bit 2=TxRDY)
DUART_DATA  equ 0FFA6h      ; DUART Ch.A RHR/THR data register
PPI_PA      equ 0FFD8h      ; 8255 Port A -> 20x4 LCD data bus D0..D7
PPI_PC      equ 0FFDCh      ; 8255 Port C -> LCD control strobes
PPI_CTL     equ 0FFDEh      ; 8255 control register (80h = all outputs)
LCD_DELAY   equ 0600h       ; ~3.3 ms busy-wait per LCD write @ 8 MHz
MAX_LEVEL   equ 10
START_LIVES equ 3
SEED_INIT   equ 0ACE1h
LFSR_TAPS   equ 0B400h      ; 16-bit maximal-length Galois LFSR

%macro JE_FAR 1
    jne %%skip
    jmp %1
%%skip:
%endmacro

start:
    push cs
    pop ds
    cld
    mov byte [active], 0
    mov word [seed], SEED_INIT

    mov dx, PPI_CTL         ; Init 8255 PPI + HD44780 20x4 LCD
    mov al, 80h
    out dx, al
    mov al, 38h             ; 8-bit, 2-line (4-line 20x4)
    call lcd_cmd
    mov al, 0Ch             ; Display ON, cursor OFF
    call lcd_cmd
    mov al, 01h             ; Clear display
    call lcd_cmd
    mov al, 06h             ; Entry mode: increment
    call lcd_cmd
    mov si, msg_ready
    call lcd_screen

main_loop:
    call uart_rx
    cmp al, 'S'
    JE_FAR cmd_start
    cmp al, 'H'
    JE_FAR cmd_hello
    cmp byte [active], 1    ; Ignore game inputs while idle
    jne main_loop
    cmp al, 'P'
    JE_FAR cmd_play
    cmp al, 'T'
    JE_FAR on_wrong
    cmp al, '0'
    jb main_loop
    cmp al, '3'
    ja main_loop

check_answer:
    xor bh, bh
    mov bl, [pos]
    cmp al, [seq+bx]
    jne on_wrong
    inc byte [pos]
    mov al, [pos]
    cmp al, [level]
    je level_cleared
    mov al, 'K'             ; Partial sequence match
    call send_status
    jmp main_loop

level_cleared:
    cmp byte [level], MAX_LEVEL
    JE_FAR victory
    inc byte [level]
    mov bl, [level]
    xor bh, bh
    dec bx
    call add_color
    jmp start_round

on_wrong:
    dec byte [lives]
    jz game_lost
    jmp start_round         ; Lives left: replay exact same sequence

game_lost:
    mov byte [active], 0
    mov al, 'G'
    call send_status
    mov si, msg_lost
    call lcd_screen
    jmp main_loop

victory:
    mov byte [active], 0
    mov al, 'W'
    call send_status
    mov si, msg_win
    call lcd_screen
    jmp main_loop

cmd_hello:
    mov al, 'H'
    call send_status
    jmp main_loop

cmd_play:
    mov si, msg_play        ; Draw LCD first, then send 'Y' ready ack
    call lcd_screen
    mov al, 'Y'
    call send_status
    jmp main_loop

cmd_start:
    mov byte [level], 1
    mov byte [lives], START_LIVES
    mov byte [active], 1
    xor bx, bx
    call add_color

start_round:
    mov byte [pos], 0
    mov al, 'R'
    call send_hdr
    xor bx, bx
.send_seq:
    mov al, [seq+bx]
    call uart_tx
    inc bx
    cmp bl, [level]
    jb .send_seq
    call send_crlf
    mov si, msg_watch       ; Update LCD after serial frame is sent
    call lcd_screen
    jmp main_loop

; Generate next pseudo-random color '0'..'3' via 8-step 16-bit Galois LFSR
add_color:
    push cx
    mov ax, [seed]
    or ax, ax
    jnz .ok
    mov ax, SEED_INIT
.ok:
    mov cx, 8
.step:
    shr ax, 1
    jnc .notap
    xor ax, LFSR_TAPS
.notap:
    loop .step
    mov [seed], ax
    and al, 03h
    add al, '0'
    mov [seq+bx], al
    pop cx
    ret

; Polled DUART Channel A I/O
uart_rx:
    mov dx, DUART_SR
.wait:
    inc word [seed]         ; Harvest timing entropy while idle
    in al, dx
    test al, 01h            ; RxRDY
    jz .wait
    mov dx, DUART_DATA
    in al, dx
    ret

uart_tx:
    push ax
    push dx
    mov dx, DUART_SR
.wait:
    in al, dx
    test al, 04h            ; TxRDY
    jz .wait
    pop dx
    pop ax
    push dx
    mov dx, DUART_DATA
    out dx, al
    pop dx
    ret

send_hdr:
    call uart_tx
    mov al, [level]
    add al, 'A'-1           ; 1..10 -> 'A'..'J'
    call uart_tx
    mov al, [lives]
    add al, '0'
    jmp uart_tx

send_crlf:
    mov al, 13
    call uart_tx
    mov al, 10
    jmp uart_tx

send_status:
    call send_hdr
    jmp send_crlf

; 20x4 HD44780 LCD driver (8255 Ports A & C, ESA 86/88-3 strobe patterns)
lcd_screen:
    push ax
    push si
    mov al, 01h
    call lcd_cmd
    mov al, 80h             ; Row 1: Title
    call lcd_cmd
    push si
    mov si, msg_title
    call lcd_puts
    pop si
    mov al, 0C0h            ; Row 2: Status message
    call lcd_cmd
    call lcd_puts
    mov al, 94h             ; Row 3: Level (1..10)
    call lcd_cmd
    mov si, msg_level
    call lcd_puts
    mov al, [level]
    cmp al, MAX_LEVEL
    jne .one
    mov al, '1'
    call lcd_data
    mov al, '0'
    jmp .put
.one:
    add al, '0'
.put:
    call lcd_data
    mov al, 0D4h            ; Row 4: Lives (0..3)
    call lcd_cmd
    mov si, msg_lives
    call lcd_puts
    mov al, [lives]
    add al, '0'
    call lcd_data
    pop si
    pop ax
    ret

lcd_puts:
    lodsb
    or al, al
    jz .done
    call lcd_data
    jmp lcd_puts
.done:
    ret

lcd_cmd:
    push ax
    push dx
    mov dx, PPI_PA
    out dx, al
    mov dx, PPI_PC
    mov al, 06h
    out dx, al
    mov al, 08h
    out dx, al
    xor al, al
    out dx, al
    jmp lcd_wait

lcd_data:
    push ax
    push dx
    mov dx, PPI_PA
    out dx, al
    mov dx, PPI_PC
    mov al, 0F4h
    out dx, al
    mov al, 0F2h
    out dx, al
    mov al, 0FAh
    out dx, al
    mov al, 0F2h
    out dx, al
lcd_wait:
    push cx
    mov cx, LCD_DELAY
.spin:
    loop .spin
    pop cx
    pop dx
    pop ax
    ret

; RAM Variables & LCD Strings
level     db 1
lives     db START_LIVES
pos       db 0
active    db 0
seed      dw SEED_INIT
seq       times MAX_LEVEL db 0
msg_title db 'SIMON SAYS - 8086', 0
msg_ready db 'PRESS START', 0
msg_watch db 'WATCH COLORS', 0
msg_play  db 'YOUR TURN', 0
msg_lost  db 'GAME OVER', 0
msg_win   db 'YOU WIN!', 0
msg_level db 'LEVEL: ', 0
msg_lives db 'LIVES: ', 0
