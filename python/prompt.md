I am a python developer, i need to create a script to import photos and sort them out in the target directory by year, month and day.
- The proces has two input parameters: source directory and target directory. Both must exist otherwise process should raise an error.
- The process needs to look for all files in the source directory including subdirectories. For each file it needs to see if it is a picture, a video or something else.
- For pictures the picture taken date and place it in the right folder in the target repository
- For videos the video capture date must be used
- For other  files a log message stating file is ignored should be done
