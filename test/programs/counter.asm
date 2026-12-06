; At 10 MHz, 40 x 255 delay iterations give about 0.106 s per count.
; The delay runs as CPU instructions; it does not stretch SPI clock pulses.
show:
    OUT R0
    LDI R2, 40
outer:
    LDI R1, 255
inner:
    ADDI R1, 0xFF
    JNZ inner
    ADDI R2, 0xFF
    JNZ outer
    ADDI R0, 1
    JMP show
