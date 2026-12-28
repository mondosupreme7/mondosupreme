import re, html
def text(path):
    b=open(path,'rb').read().decode('latin-1')
    b=re.sub(r'(?is)<(script|style).*?</\1>',' ',b)
    t=html.unescape(re.sub('<[^>]+>',' ',b))
    return re.sub(r'\s+',' ',t)
