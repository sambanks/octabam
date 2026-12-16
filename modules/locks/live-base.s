#NO_APP
	.file	"live-base.c"
	.text
	.align	2
	.globl	lk_restore_live_base
	.type	lk_restore_live_base, @function
lk_restore_live_base:
	lea (-24,%sp),%sp
	mov3q.l #7,%d0
	movem.l #7196,(%sp)
	move.l 28(%sp),%d3
	cmp.l %d3,%d0
	jcs .L1
	move.l 1187521622,%a4
	tst.l %a4
	jeq .L1
	move.b 269161679,%d0
	mov3q.l #3,%d1
	mov3q.l #4,%d2
	and.l %d1,%d0
	mulu.w #6322,%d0
	add.l %d0,%a4
	lea (%a4,%d3.l),%a0
	add.l #585122,%a0
	mvz.b (%a0),%d1
	cmp.l %d1,%d2
	jcs .L1
	moveq #24,%d4
	moveq #30,%d0
	muls.l %d3,%d4
	muls.l %d3,%d0
	mulu.w #6,%d1
	moveq #72,%d2
	sub.l %a0,%a0
	muls.l %d3,%d2
	move.l %d4,%a3
	move.l %d3,%d4
	lsl.l #6,%d4
	add.l #585130,%d0
	add.l #585364,%a3
	add.l %d1,%d0
	add.l %a4,%a3
	add.l #-2147481584,%d2
	add.l %d0,%a4
	move.l %d4,%a1
	add.l #-2147481008,%a1
.L6:
	lea (%a0,%d2.l),%a2
	mov3q.l #5,%d0
	cmp.l %a0,%d0
	jcc .L12
	move.b (%a3,%a0.l),%d1
	addq.l #1,%a0
	mvz.b %d1,%d0
	move.b %d1,(%a2)
	moveq #30,%d1
	lsl.l #8,%d0
	move.w %d0,(%a1)+
	cmp.l %a0,%d1
	jne .L6
	move.l %d3,28(%sp)
	movem.l (%sp),#7196
	lea (24,%sp),%sp
	jmp 1074387488
.L1:
	movem.l (%sp),#7196
	lea (24,%sp),%sp
	rts
.L12:
	move.b (%a4,%a0.l),%d1
	addq.l #1,%a0
	mvz.b %d1,%d0
	move.b %d1,(%a2)
	lsl.l #8,%d0
	move.w %d0,(%a1)+
	jra .L6
	.size	lk_restore_live_base, .-lk_restore_live_base
	.align	2
	.globl	lk_read_live_base
	.type	lk_read_live_base, @function
lk_read_live_base:
	lea (-20,%sp),%sp
	mov3q.l #7,%d1
	move.l 24(%sp),%d0
	movem.l #7180,(%sp)
	move.l 28(%sp),%a2
	cmp.l %d0,%d1
	jcs .L13
	move.l 1187521622,%a3
	tst.l %a3
	jeq .L13
	move.b 269161679,%d1
	mov3q.l #3,%d2
	mov3q.l #4,%d3
	and.l %d2,%d1
	mulu.w #6322,%d1
	add.l %d1,%a3
	lea (%a3,%d0.l),%a0
	add.l #585122,%a0
	mvz.b (%a0),%d2
	cmp.l %d2,%d3
	jcs .L13
	moveq #30,%d1
	moveq #24,%d3
	muls.l %d0,%d1
	muls.l %d3,%d0
	mulu.w #6,%d2
	sub.l %a0,%a0
	add.l #585130,%d1
	move.l %d0,%a1
	add.l #585364,%a1
	move.l %d1,%d0
	add.l %a3,%a1
	add.l %d2,%d0
	add.l %d0,%a3
.L17:
	mov3q.l #5,%d0
	cmp.l %a0,%d0
	jcc .L26
	lea (%a1,%a0.l),%a4
	moveq #30,%d0
	move.b (%a4),(%a2,%a0.l)
	addq.l #1,%a0
	cmp.l %a0,%d0
	jne .L17
.L13:
	movem.l (%sp),#7180
	lea (20,%sp),%sp
	rts
.L26:
	lea (%a3,%a0.l),%a4
	move.b (%a4),(%a2,%a0.l)
	addq.l #1,%a0
	jra .L17
	.size	lk_read_live_base, .-lk_read_live_base
	.ident	"GCC: (crosstool-NG UNKNOWN) 14.2.0"
