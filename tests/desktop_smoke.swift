func check(_ condition: Bool, _ message: String) {
    if !condition { print("FAIL: " + message); fflush(stdout); delegate.process?.terminate(); exit(1) }
}
var attempts = 0
var testStarted = false
Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { timer in
    attempts += 1
    if attempts > 40 { print("FAIL startup timeout"); delegate.process?.terminate(); exit(1) }
    guard delegate.started, delegate.hasPetGeometry, !testStarted else { return }
    delegate.petView.evaluateJavaScript("typeof window.desktopActivate === 'function'") { result, error in
        guard result as? Bool == true, !testStarted else { return }
        testStarted = true
        timer.invalidate()
        check(delegate.chatView == nil, "no chat web view before first open")
        delegate.hidePet()
        check(delegate.pointerMonitors.isEmpty, "hidden pet releases pointer monitors")
        delegate.showPet()
        check(delegate.pointerMonitors.count == 2, "pointer monitors restored")
        check(!delegate.pet.isOpaque && !delegate.chat.isOpaque, "transparent windows")
        check(!delegate.pet.styleMask.contains(.titled) && !delegate.chat.styleMask.contains(.titled), "no system title bars")
        check(delegate.pet is NSPanel && delegate.pet.styleMask.contains(.nonactivatingPanel), "pet uses nonactivating panel")
        check(!delegate.pet.hidesOnDeactivate, "pet survives switching apps")
        if #available(macOS 13.0, *) {
            check(delegate.pet.collectionBehavior.contains(.canJoinAllApplications), "pet joins other apps full screen spaces")
        }
        check(delegate.chat.canBecomeKey, "borderless chat accepts keyboard focus")
        check(!delegate.petAcceptsMouse(at: NSPoint(x: 0,y: 0)), "empty space passes clicks")
        check(delegate.petAcceptsMouse(at: NSPoint(x: delegate.petBounds.midX,y: delegate.petBounds.midY)), "character accepts clicks")
        delegate.petView.evaluateJavaScript("(()=>{const b=document.getElementById('bubble');const a=b.style.animation;b.style.animation='none';b.classList.remove('hidden');const r=b.getBoundingClientRect();b.classList.add('hidden');b.style.animation=a;return r.bottom;})()") { value, _ in
            let spriteTop = delegate.petView.bounds.height - delegate.petBounds.maxY
            check(abs(spriteTop - ((value as? Double) ?? 0) - 26) < 3, "bubble follows visible sprite height")
        }
        let savedOrigin = delegate.pet.frame.origin
        for screen in NSScreen.screens {
            let high = NSPoint(x: screen.frame.midX, y: screen.visibleFrame.maxY)
            delegate.keepOnScreen(delegate.pet, on: screen, proposed: high)
            let antenna = delegate.pet.frame.minY + delegate.petBounds.maxY
            check(abs(antenna - screen.visibleFrame.maxY) < 2, "antenna can reach menu bar")
            check(delegate.bubbleBelow, "speech below when close to menu bar")
            let cardTop = delegate.bubbleTop ?? -1
            delegate.petView.evaluateJavaScript("(()=>{const b=document.getElementById('bubble');b.classList.remove('hidden');b.style.animation='none';const r=b.getBoundingClientRect();b.classList.add('hidden');b.style.animation='';return [r.top,r.bottom,innerHeight]})()") { result, _ in
                guard let edges = result as? [Double], edges.count == 3 else { check(false, "measure lower bubble");return }
                check(abs(edges[0]-cardTop)<2 && edges[1]<=edges[2], "lower bubble fits below sprite")
            }

            for right in [false, true] {
                let edge = right ? screen.frame.maxX : screen.frame.minX
                let spriteEdge = right ? delegate.petBounds.maxX : delegate.petBounds.minX
                // Exercise the portion of this edge shared with a second display, if any.
                let neighbor = NSScreen.screens.first { other in
                    let adjacent = right ? other.frame.minX == edge : other.frame.maxX == edge
                    return adjacent && other.frame.maxY > screen.frame.minY && other.frame.minY < screen.frame.maxY
                }
                let y = neighbor.map { (max(screen.frame.minY,$0.frame.minY) + min(screen.frame.maxY,$0.frame.maxY)) / 2 } ?? screen.frame.midY
                delegate.pet.setFrameOrigin(NSPoint(x: edge - spriteEdge, y: y - delegate.petBounds.midY))
                delegate.keepOnScreen(delegate.pet, on: screen)
                if neighbor != nil {
                    check(screen.frame.contains(delegate.pet.frame), "whole panel clears display seam")
                    let body = delegate.petBounds.offsetBy(dx: delegate.pet.frame.minX, dy: delegate.pet.frame.minY)
                    check(abs((right ? body.maxX : body.minX) - edge)<1, "visible character touches seam")
                    check(delegate.petAcceptsMouse(at: NSPoint(x:delegate.petBounds.midX,y:delegate.petBounds.midY)), "seam character stays draggable")
                } else {
                    check(abs(delegate.pet.frame.minX + (right ? delegate.petBounds.maxX : delegate.petBounds.minX) - edge)<2, "character can touch outer edge")
                }
            }
        }
        delegate.pet.setFrameOrigin(savedOrigin)
        let original = delegate.pet.frame.origin
        let startPoint = NSPoint(x: delegate.petBounds.midX,y: delegate.petBounds.midY)
        let screenStart = delegate.pet.convertPoint(toScreen: startPoint)
        func pointer(_ type: NSEvent.EventType, _ screen: NSPoint) {
            let point = delegate.pet.convertPoint(fromScreen: screen)
            let event = NSEvent.mouseEvent(with: type, location: point, modifierFlags: [],
                timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: delegate.pet.windowNumber,
                context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!
            check(delegate.handlePointer(event,in: delegate.pet), "native pointer handled")
        }
        pointer(.leftMouseDown, screenStart)
        pointer(.leftMouseDragged, NSPoint(x: screenStart.x-20,y: screenStart.y+10))
        pointer(.leftMouseUp, NSPoint(x: screenStart.x-20,y: screenStart.y+10))
        check(!delegate.chat.isVisible, "drag does not open chat")
        check(delegate.pet.frame.origin != original, "drag moves character")

        delegate.petView.evaluateJavaScript("document.getElementById('avatar').click()") { _, error in
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                check(delegate.chat.isVisible && delegate.chatView != nil, "click pet opens chat")
                if let screen = delegate.pet.screen {
                    check(screen.visibleFrame.contains(delegate.chat.frame), "chat stays on pet screen")
                    let sprite = delegate.petBounds.offsetBy(dx: delegate.pet.frame.minX,dy: delegate.pet.frame.minY)
                    let leftGap = sprite.minX - delegate.chat.frame.maxX
                    let rightGap = delegate.chat.frame.minX - sprite.maxX
                    if screen.visibleFrame.width >= delegate.pet.frame.width + delegate.chat.frame.width + 24 {
                        check(abs(leftGap - 16) <= 8 || abs(rightGap - 16) <= 8, "chat opens beside pet")
                    }
                }
                delegate.chatView.evaluateJavaScript("for(let i=0;i<30;i++){const e=document.createElement('div');e.textContent='用于检查窗口缩放的聊天记录 '+i;e.style.minHeight='40px';document.getElementById('history').appendChild(e);} document.getElementById('history').scrollTop=100000;document.getElementById('message').value='未发送的草稿'; document.getElementById('chat-size').click()") { _, error in
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                        check(delegate.chat.contentView!.bounds.width == 640, "expand native chat")
                        delegate.chatView.evaluateJavaScript("(()=>{const h=document.getElementById('history');return h.scrollHeight-h.clientHeight-h.scrollTop})()") { value, _ in
                            check(abs((value as? Double) ?? 999)<2, "expanded chat stays at latest message")
                        }
                        delegate.chatView.evaluateJavaScript("document.getElementById('message').value") { value, _ in
                            check(value as? String == "未发送的草稿", "draft retained")
                            delegate.chatView.evaluateJavaScript("document.getElementById('message').value='演示睡觉';document.getElementById('form').requestSubmit()") { _, error in
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
                                    check(delegate.petBounds.width>delegate.petBounds.height, "sleep demo renders even when obscured")
                                    delegate.petView.takeSnapshot(with: nil) { image, error in
                                        if let data = image?.tiffRepresentation, let rep = NSBitmapImageRep(data: data) {
                                            check((rep.colorAt(x: 0,y: 0)?.alphaComponent ?? 1)<0.01, "transparent screenshot corner")
                                            try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: "/tmp/deskpal-pet-smoke.png"))
                                        }
                                    }
                                    delegate.chatView.takeSnapshot(with: nil) { image, error in
                                        check(image != nil, "chat snapshot")
                                        if let data = image?.tiffRepresentation, let rep = NSBitmapImageRep(data: data) {
                                            check((rep.colorAt(x: 0,y: 0)?.alphaComponent ?? 1)<0.01, "transparent screenshot corner")
                                            try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: "/tmp/deskpal-chat-smoke.png"))
                                        }
                                        delegate.chatView.evaluateJavaScript("document.getElementById('close').click()") { _, _ in
                                            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                                                check(!delegate.chat.isVisible && delegate.pet.isVisible, "close chat keeps pet")
                                                let item = NSMenuItem()
                                                delegate.togglePin(item)
                                                check(delegate.pet.level == .floating, "pin window")
                                                delegate.showChat()
                                                delegate.chatView.evaluateJavaScript("document.getElementById('chat-size').click()") { _, _ in
                                                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                                                        check(delegate.chat.contentView!.bounds.width == 380, "shrink native chat")
                                                        delegate.chatView.evaluateJavaScript("(()=>{const h=document.getElementById('history');return h.scrollHeight-h.clientHeight-h.scrollTop})()") { value, _ in
                                                            check(abs((value as? Double) ?? 999)<2, "shrunk chat stays at latest message")
                                                        }
                                                        let chatOrigin = delegate.chat.frame.origin
                                                        let down = NSPoint(x: 50,y: delegate.chat.frame.height-35)
                                                        let screenDown = delegate.chat.convertPoint(toScreen: down)
                                                        for type in [NSEvent.EventType.leftMouseDown,.leftMouseDragged,.leftMouseUp] {
                                                            let target = type == .leftMouseDown ? screenDown : NSPoint(x:screenDown.x+10,y:screenDown.y+10)
                                                            let event = NSEvent.mouseEvent(with:type,location:delegate.chat.convertPoint(fromScreen:target),
                                                                modifierFlags:[],timestamp:0,windowNumber:delegate.chat.windowNumber,
                                                                context:nil,eventNumber:1,clickCount:1,pressure:1)!
                                                            check(delegate.handlePointer(event,in:delegate.chat),"chat header drag handled")
                                                        }
                                                        check(delegate.chat.frame.origin != chatOrigin,"chat header moves window")
                                                        let inputClick = NSEvent.mouseEvent(with:.leftMouseDown,location:NSPoint(x:50,y:50),
                                                            modifierFlags:[],timestamp:0,windowNumber:delegate.chat.windowNumber,
                                                            context:nil,eventNumber:1,clickCount:1,pressure:1)!
                                                        check(!delegate.handlePointer(inputClick,in:delegate.chat),"input clicks reach WebKit")

                                                        delegate.wake()
                                                        print("PASS transparent windows, drag, click-through geometry, adjacent chat, resize, draft, demo, pin, wake callback")
                                                        fflush(stdout)
                                                        NSApp.terminate(nil)
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
app.run()
