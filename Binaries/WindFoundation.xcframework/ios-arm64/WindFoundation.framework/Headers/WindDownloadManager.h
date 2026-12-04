//
//  WindDownloadManager.h
//  WindFoundation
//
//  Created by duyuwei on 2025/9/12.
//

#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

typedef void(^WindDownloadProgressBlock)(float progress);

typedef void(^WindDownloadCompletionBlock)(NSString * _Nullable filePath, NSError * _Nullable error);

typedef NS_ENUM(NSUInteger, WindDownloadStatus) {
    WindDownloadStatusWaiting,
    WindDownloadStatusRunning,
    WindDownloadStatusPaused,
    WindDownloadStatusCompleted,
    WindDownloadStatusFailed,
    WindDownloadStatusCanceled
};

typedef NSString WindDownloadTaskIdentifier;

@interface WindDownloadManager : NSObject

+ (instancetype)sharedManager;

/// 最大同时下载数，defalut： 3
@property (nonatomic, assign) NSInteger maxConcurrentDownloads;

/// 开始下载
- (WindDownloadTaskIdentifier *)startDownloadWithURL:(NSString *)urlStr
                    progress:(WindDownloadProgressBlock _Nullable)progressBlock
                  completion:(WindDownloadCompletionBlock)completionBlock;

/// 暂停下载
- (void)pauseDownloadWithTaskIdentifier:(WindDownloadTaskIdentifier *)taskIdentifier;

/// 恢复下载
- (void)resumeDownloadWithTaskIdentifier:(WindDownloadTaskIdentifier *)taskIdentifier;

/// 取消下载
- (void)cancelDownloadWithTaskIdentifier:(WindDownloadTaskIdentifier *)taskIdentifier;

/// 下载状态
- (WindDownloadStatus)getStatusForTaskIdentifier:(WindDownloadTaskIdentifier *)taskIdentifier;

@end

NS_ASSUME_NONNULL_END
