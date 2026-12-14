// Sliding window, transposed on write so both passes read contiguous rows.
fn smooth(src: &[u32], dst: &mut [u32], width: usize, height: usize, radius: usize) {
    for y in 0..height {
        let row = &src[y*width..(y+1)*width];
        let mut rgb = [0u32;3];
        let mut right = 0;
        let mut left = 0;
        for x in 0..width {
            while right < width.min(x+radius+1) {
                for c in 0..3 { rgb[c] += (row[right] >> (8*c)) & 255; }
                right += 1;
            }
            if x > radius {
                for c in 0..3 { rgb[c] -= (row[left] >> (8*c)) & 255; }
                left += 1;
            }
            dst[x*height+y] = average(rgb,(right-left) as u32);
        }
    }
}

fn average(rgb:[u32;3], n:u32) -> u32 {
    0xff000000 | (rgb[0]/n) | ((rgb[1]/n)<<8) | ((rgb[2]/n)<<16)
}

// Caller locks only the clipped effect rectangle. No sampling outside it.
#[no_mangle]
pub unsafe extern "C" fn filter(data:*mut u8, stride:isize, w:usize, h:usize, size:usize, pixelate:i32) {
    let size=size.clamp(1,64);
    let row = |y:usize| data.offset(stride*y as isize) as *mut u32;
    if pixelate != 0 {
        for top in (0..h).step_by(size) {
            for left in (0..w).step_by(size) {
                let bottom=h.min(top+size);
                let right=w.min(left+size);
                let mut rgb=[0;3];
                for y in top..bottom {
                    for x in left..right {
                        let p=row(y).add(x).read_unaligned();
                        for c in 0..3 { rgb[c]+=(p>>(8*c))&255; }
                    }
                }
                let value=average(rgb,((bottom-top)*(right-left)) as u32);
                for y in top..bottom {
                    for x in left..right { row(y).add(x).write_unaligned(value); }
                }
            }
        }
    } else {
        let mut src=vec![0u32;w*h];
        let mut temp=vec![0u32;w*h];
        for y in 0..h { std::ptr::copy_nonoverlapping(row(y),src.as_mut_ptr().add(y*w),w); }
        for _ in 0..2 {
            smooth(&src,&mut temp,w,h,size);
            smooth(&temp,&mut src,h,w,size);
        }
        for y in 0..h { std::ptr::copy_nonoverlapping(src.as_ptr().add(y*w),row(y),w); }
    }
}

#[test]
fn effect_edges() {
    let mut p=[0u32,0xffffff,42,77,0xffffff,0,42,77];
    unsafe { filter(p.as_mut_ptr().cast(),16,3,2,2,1); }
    assert_eq!(p,[0xff7f7f7f,0xff7f7f7f,0xff00002a,77,0xff7f7f7f,0xff7f7f7f,0xff00002a,77]);
    unsafe { filter(p.as_mut_ptr().add(4).cast(),-16,3,2,10,0); }
    assert_eq!(p[0],p[6]);
    assert_eq!(p[3],77);
    assert_eq!(p[7],77);
}
