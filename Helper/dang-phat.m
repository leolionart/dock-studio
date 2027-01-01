// Đọc bài đang phát từ macOS: tên, tác giả, album, ảnh bìa, vị trí.
// Từ macOS 15.4, MediaRemote chỉ trả lời tiến trình của Apple, nên thư viện này được nạp bằng /usr/bin/perl (xem NowPlaying.swift).
// Mỗi lần có thay đổi thì in một dòng JSON. Nhận lệnh qua stdin: "toggle", "next", "previous", "seek <giây>". Stdin đóng thì thoát.
#import <Foundation/Foundation.h>
#import <dlfcn.h>

@interface NSObject (MediaRemote)
- (id)initWithPlayerPath:(id)p;
- (void)requestNowPlayingItemArtworkOnQueue:(dispatch_queue_t)q completion:(void (^)(id, NSError *))c;
- (NSData *)imageData;
@end

static id get(id o, NSString *k) { @try { return [o valueForKeyPath:k]; } @catch (NSException *e) { return nil; } }
static void emit(NSDictionary *d) {
    NSData *j = [NSJSONSerialization dataWithJSONObject:d options:0 error:nil]; if (!j) return;
    fwrite(j.bytes, 1, j.length, stdout); fputc('\n', stdout); fflush(stdout);
}

__attribute__((visibility("default"))) void dang_phat(void *a, void *b) {
    void *h = dlopen("/System/Library/PrivateFrameworks/MediaRemote.framework/MediaRemote", RTLD_NOW);
    Class R = NSClassFromString(@"MRNowPlayingRequest"); if (!h || !R) return;
    Boolean (*send)(int, CFDictionaryRef) = dlsym(h, "MRMediaRemoteSendCommand"); void (*seek)(double) = dlsym(h, "MRMediaRemoteSetElapsedTime");
    [NSThread detachNewThreadWithBlock:^{
        char l[64];
        while (fgets(l, sizeof l, stdin)) {
            if (!strncmp(l, "seek ", 5)) { if (seek) seek(atof(l + 5)); }
            else if (send) { int c = !strncmp(l, "toggle", 6) ? 2 : !strncmp(l, "next", 4) ? 4 : !strncmp(l, "previous", 8) ? 5 : -1; if (c > 0) send(c, NULL); }
        }
        exit(0);
    }];
    NSString *last = @"", *art = @""; double base = 0;
    for (;; usleep(1000000)) @autoreleasepool {
        id path = get(R, @"localNowPlayingPlayerPath"), item = get(R, @"localNowPlayingItem"); NSDictionary *d = get(item, @"nowPlayingInfo");
        NSString *(^s)(NSString *) = ^NSString *(NSString *k) { id v = d[[@"kMRMediaRemoteNowPlayingInfo" stringByAppendingString:k]]; return [v isKindOfClass:NSString.class] ? v : @""; };
        double (^n)(NSString *) = ^double(NSString *k) { id v = d[[@"kMRMediaRemoteNowPlayingInfo" stringByAppendingString:k]]; double x = [v isKindOfClass:NSNumber.class] ? [v doubleValue] : 0; return isfinite(x) ? x : 0; };
        NSString *app = get(path, @"client.parentApplicationBundleIdentifier") ?: get(path, @"client.bundleIdentifier") ?: @"", *title = s(@"Title");
        BOOL on = [get(R, @"localIsPlaying") boolValue]; double rate = on ? MAX(n(@"PlaybackRate"), 0) : 0, now = NSDate.date.timeIntervalSince1970;
        NSDate *at = d[@"kMRMediaRemoteNowPlayingInfoTimestamp"]; double pos = n(@"ElapsedTime") + ([at isKindOfClass:NSDate.class] ? (now - at.timeIntervalSince1970) * rate : 0), zero = pos - now * (on ? 1 : 0);
        NSString *key = [@[app, title, s(@"Artist"), s(@"Album"), @(n(@"Duration")), @(on)] componentsJoinedByString:@"\x1f"];
        if (![key isEqual:last] || fabs(zero - base) > 2) {
            last = key; base = zero;
            emit(@{@"app": app, @"title": title, @"artist": s(@"Artist"), @"album": s(@"Album"), @"duration": @(n(@"Duration")), @"position": @(MAX(pos, 0)), @"playing": @(on)});
        }
        // Ảnh bìa thường tới sau tên bài, nên theo dõi riêng.
        NSString *pic = [NSString stringWithFormat:@"%@\x1f%@\x1f%@", app, title, s(@"ArtworkIdentifier")];
        if (title.length && ![pic isEqual:art]) {
            dispatch_semaphore_t done = dispatch_semaphore_create(0); __block NSData *img = nil; id q = [[R alloc] initWithPlayerPath:path];
            if (![q respondsToSelector:@selector(requestNowPlayingItemArtworkOnQueue:completion:)]) { art = pic; continue; }
            [q requestNowPlayingItemArtworkOnQueue:dispatch_get_global_queue(0, 0) completion:^(id x, NSError *e) { if ([x respondsToSelector:@selector(imageData)]) img = [x imageData]; dispatch_semaphore_signal(done); }];
            if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC))) continue;
            art = pic; if (img.length) emit(@{@"app": app, @"title": title, @"art": [img base64EncodedStringWithOptions:0]});
        }
    }
}
