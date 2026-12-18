#import <AppKit/AppKit.h>
#import <mach-o/getsect.h>
#import <mach-o/ldsyms.h>

// Build using clang -fobjc-arc -framework AppKit Watch.m -Wl,-sectcreate,__TEXT,__tour,Watch.lua -o Watch
// Golly needs a file URL. Export the embedded tour into the user's temp directory.
int main(void) {
    @autoreleasepool {
        NSWorkspace *workspace = NSWorkspace.sharedWorkspace;
        NSURL *golly = [workspace URLForApplicationWithBundleIdentifier:@"net.sourceforge.golly"];
        unsigned long length = 0;
        const void *bytes = getsectiondata(&_mh_execute_header, "__TEXT", "__tour", &length);
        if (!golly || !bytes || length == 0) {
            NSAlert *alert = [[NSAlert alloc] init];
            alert.messageText = @"This tour needs Golly";
            alert.informativeText = @"Check that Golly is installed and the launcher is intact.";
            [alert runModal];
            return 1;
        }
        NSData *data = [NSData dataWithBytes:bytes length:length];
        NSURL *script = [NSFileManager.defaultManager.temporaryDirectory
                         URLByAppendingPathComponent:@"local.gameoflife.FullCycle-1e5de2d3.lua"];
        NSError *writeError = nil;
        if (![data writeToURL:script options:NSDataWritingAtomic error:&writeError]) {
            [[NSAlert alertWithError:writeError] runModal];
            return 1;
        }
        [workspace openURLs:@[script] withApplicationAtURL:golly
          configuration:[NSWorkspaceOpenConfiguration configuration]
          completionHandler:^(NSRunningApplication *app, NSError *error) {
             dispatch_async(dispatch_get_main_queue(), ^{
                 if (error) [[NSAlert alertWithError:error] runModal];
                 exit(error != nil);
             });
        }];
        [[NSRunLoop mainRunLoop] run];
    }
}
