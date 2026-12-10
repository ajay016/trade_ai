"""Bounded database paging and URL state shared by HTML lists and JSON APIs."""
from django.core.paginator import Paginator


def link(request, **changes):
    query=request.GET.copy()
    query.pop('offset',None)
    for key,value in changes.items():
        if value is None:query.pop(key,None)
        else:query[key]=str(value)
    return '?'+query.urlencode()


def page_window(current,total):
    numbers=sorted(set(range(1,min(3,total)+1)) | set(range(max(1,total-2),total+1)) |
        set(range(max(1,current-1),min(total,current+1)+1)))
    result=[]
    for number in numbers:
        if result and number-result[-1]>1:
            previous=result[-1]
            result.append(previous+1 if number-previous==2 else None)
        result.append(number)
    return result


def paginate(request,query,sorts,default,*,default_size=10,prefix=''):
    sort=request.GET.get(prefix+'sort',default)
    if sort.lstrip('-') not in sorts:raise ValueError('Invalid sort column.')
    field=sorts[sort.lstrip('-')]
    # A unique tie-break prevents equal timestamps/labels drifting across pages.
    query=query.order_by(('-' if sort.startswith('-') else '')+field,'pk')
    page,meta=paginate_ordered(request,query,default_size=default_size,prefix=prefix)
    meta['sort']=sort
    headers={key:dict(url=link(request,**{prefix+'sort':'-'+key if sort==key else key,prefix+'page':1}),
        direction='ascending' if sort==key else 'descending' if sort=='-'+key else 'none') for key in sorts}
    return page,meta,headers


def paginate_ordered(request,query,*,default_size=10,prefix=''):
    """Page a query or projection that already defines a stable, unique ordering."""
    def url(**changes):return link(request,**{prefix+k:v for k,v in changes.items()})
    size=int(request.GET.get(prefix+'page_size',default_size))
    if size not in (10,25,50,100):raise ValueError('Choose 10, 25, 50 or 100 rows per page.')
    number=int(request.GET.get(prefix+'page','1'))
    if number<1 or number>10000000:raise ValueError('Invalid page number.')
    page=Paginator(query,size).get_page(number)
    meta=dict(number=page.number,total=page.paginator.num_pages,count=page.paginator.count,
        size=size,start=page.start_index(),end=page.end_index(),prefix=prefix,
        label=(prefix.replace('_',' ').strip().capitalize()+' pagination') if prefix else 'Table pagination',
        first=url(page=1) if page.has_previous() else None,
        previous=url(page=page.number-1) if page.has_previous() else None,
        next=url(page=page.number+1) if page.has_next() else None,
        last=url(page=page.paginator.num_pages) if page.has_next() else None,
        links=[dict(number=n,current=n==page.number,url=url(page=n) if n else None)
               for n in page_window(page.number,page.paginator.num_pages)])
    return page,meta
