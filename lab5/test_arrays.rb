# TEST ARRAYS FOR REGEX TESTER
# ----------------------------
%w[http://www.google.com 
   apidock.com 
   www.microsoft.com 
   http://www.heimann-family.org 
   http://www.kli.org 
   http://www.acac.net 
   https://www.cmu.edu 
   https://67443.cmuis.net 
   www.amazon.co.uk  
   ftp://ftp.ruby-lang.org]

%w[1234567890123456 
   1234-5678-9012-3456 
   1234\ 5678\ 9012\ 3456 
   1234567890 
   #1234567890123456 
   1234|5678|9012|3456 
   12345678901234567]

# INITIAL REGEX PATTERN FOR REGEX TESTER
# --------------------------------------
pattern = /^(https?:\/\/)?www\.\w+\.(com|edu|org)$/