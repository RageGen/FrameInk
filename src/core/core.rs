use std::cell::RefCell;

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Mark {
    kind: i32, x: i32, y: i32, end_x: i32, end_y: i32, label: i32
}

#[derive(Default)]
struct History {
    edits: Vec<Mark>,
    cursor: usize,
}
thread_local! { static SESSION: RefCell<History> = RefCell::default(); }

// All entry points run on the Windows UI thread. Labels index session-owned strings.
#[no_mangle]
pub extern "C" fn edit(action: i32, mark: Mark) -> i32 {
    SESSION.with(|cell| {
        let h = &mut *cell.borrow_mut();
        match action {
            0 => *h = History::default(),
            1 => {
                h.edits.truncate(h.cursor);
                h.edits.push(mark);
                h.cursor += 1;
            }
            2 => h.cursor = h.cursor.saturating_sub(1),
            3 => h.cursor = (h.cursor + 1).min(h.edits.len()),
            _ => (),
        }
        h.cursor as i32
    })
}

#[no_mangle]
pub extern "C" fn command(index: usize) -> Mark {
    SESSION.with(|cell| cell.borrow().edits.get(index).copied().unwrap_or_default())
}

#[no_mangle]
pub extern "C" fn bounds(m: Mark) -> Mark {
    Mark { x:m.x.min(m.end_x), y:m.y.min(m.end_y),
        end_x:m.x.max(m.end_x), end_y:m.y.max(m.end_y), ..m }
}

// Apply opaque masks last, even when other tools overlap them.
// Caller supplies a writable 32bpp bitmap with signed byte stride.
#[no_mangle]
pub unsafe extern "C" fn seal(data:*mut u8, stride:isize, w:i32, height:i32) {
    SESSION.with(|cell| {
        let h = cell.borrow();
        for &item in &h.edits[..h.cursor] {
            if item.kind != 5 { continue }
            let r = bounds(item);
            for y in r.y.max(0)..r.end_y.min(height) {
                let row = data.offset(stride * y as isize) as *mut u32;
                for x in r.x.max(0)..r.end_x.min(w) {
                    row.add(x as usize).write_unaligned(0xff000000);
                }
            }
        }
    });
}

#[test]
fn masks_and_history() {
    let m = Mark {kind:5,x:3,y:2,end_x:-1,end_y:1,label:0};
    assert_eq!(bounds(m).x,-1);
    edit(1,m);
    let mut pixels = [42u32;8];
    unsafe { seal(pixels.as_mut_ptr().cast(),16,4,2) }
    assert_eq!(pixels,[42,42,42,42,0xff000000,0xff000000,0xff000000,42]);
    assert_eq!(edit(2,m),0);
    assert_eq!(edit(3,m),1);
    edit(2,m);
    edit(1,Mark::default());
    assert_eq!(edit(3,m),1);
    assert_eq!(command(0).kind,0);
}
include!("effects.rs");
