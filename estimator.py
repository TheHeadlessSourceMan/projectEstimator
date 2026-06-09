"""
Estimator tool for spec-ing out programming jobs
"""

import os
import json


HERE=os.path.abspath(__file__).rsplit(os.sep,1)[0]+os.sep


class Bill:
    """
    A bill/check/receipt
    """

    def __init__(self,hourlyRate:float=75):
        self.items=[] # [[name,qty,difficulty]]
        self.hourlyRate=hourlyRate

    def add(self,name:str,qty:int,difficulty:float=1.0):
        """[summary]

        Args:
            name ([type]): doing what
            qty ([type]): how much in hours
            difficulty ([type]): percent
        """
        self.items.append([name,qty,difficulty])

    def addHeading(self,heading:str):
        """
        Append a heading section to the bill
        """
        self.items.append([heading])

    @property
    def csv(self)->str:
        """
        The bill as csv data
        """
        sep=','
        ret=[
            sep.join(['category','name','rate','qty','subtotal'])
        ]
        total=0.0
        for line in self.items:
            if len(line)==1:
                # heading
                line='"%s"'%line[0]
            else:
                difficultyRate=line[2]*self.hourlyRate # hourlyrate*difficulty
                sub=line[1]*difficultyRate
                total+=sub
                line=',"%s",%0.0f,%i,$%0.02f'% \
                    (line[0],difficultyRate,line[1],sub)
            ret.append(line)
        ret.append('')
        ret.append('SUBTOTAL,,,,$%0.02f'%total)
        ret.append('TAX,,,,$%0.02f'%0)
        ret.append('TOTAL,,,,$%0.02f'%total)
        return '\n'.join(ret)

    def __repr__(self)->str:
        return self.csv


class Estimator:
    """
    Tool for estimating a programming job
    """
    def __init__(self):
        self._info={
            'api':{},
            'uiFrameworks':{},
            'multipliers':{},
            'databases':{},
            'logins':{}}
        self._defaultLoginRate=None
        self.load()

    @property
    def defaultLoginRate(self)->float:
        """
        labor rate to use when the labor rate is unknown
        """
        if self._defaultLoginRate is None:
            percent=0.80 # assume any unknown will be this percent as difficult as the known # noqa: ignore=E501 # pylint: disable=line-too-long
            maxRate=0
            minRate=999
            for loginVal in self._info.logins.values():
                if loginVal>maxRate:
                    maxRate=loginVal
                if loginVal<minRate:
                    minRate=loginVal
            return minRate+(maxRate-minRate)*percent

    def load(self,filename:str=None):
        """
        Load an estimate from JSON
        """
        if filename is None:
            filename=HERE+'featureToTime.json'
        data=open(filename,'rb').read().decode('utf-8')
        self._info=json.loads(data)

    def estimateFile(self,filename:str)->Bill:
        """
        Perform the estimate and generate a bill
        """
        data=open(filename,'rb').read().decode('utf-8')
        feature=json.loads(data)
        bill=Bill()
        return self.estimate(feature,bill)

    def estimate(self,feature,bill:Bill)->Bill:
        """
        create an estimate for a single feature

        Args:
            feature ([type]): [description]
            bill ([type]): [description]

        Returns:
            [type]: [description]
        """
        add=feature.get('add',{})
        logins=add.get('logins')
        if logins:
            bill.addHeading('Logins')
            for login in logins:
                v=self._info.get('logins').get(login)
                if v is None:
                    v=self.defaultLoginRate
                    print(f'WARN: logging into "{login}" is unknown.')
                    print(f'Assuming {v} hours...')
                bill.add('login to %s'%login,v)
        for page in add.get('pages',[]):
            bill.addHeading('%s - %s'%(feature.get('name'),page.get('name')))
            # estimate how long the api calls will take to implement
            for api,calls in page.get('apiCalls',{}).items():
                v=self._info.get('api',{}).get(api)
                if v is None:
                    v=8 # TODO: Estimate better
                    warning=' '.join((
                        f'WARN: unknown api "{api}".',
                        'Estimating {v} hours per call'))
                    print(warning)
                numCalls=len(calls)
                bill.add('api - %s (%d calls)'%(api,numCalls),v*numCalls)
            # estimate how long ui stuff will take
            ui=page.get('ui')
            if ui is not None:
                framework=ui.get('framework')
                controls=int(ui.get('controls',0))
                customControls=int(ui.get('customControls',0))
                uiRates=self._info.get('uiFrameworks',{}).get(framework)
                if uiRates is None:
                    uiRates={
                        "control":6,
                        "customcontrol":9999
                    }
                    print('Unknown rate for ui framework "%s"'%framework)
                if controls>0:
                    sub=uiRates['control']*controls
                    bill.add('(%d) %s controls'%(controls,framework),sub)
                if customControls>0:
                    sub=uiRates['customcontrol']*controls
                    line=f'({controls}) {framework} custom controls'
                    bill.add(line,sub)
            # estimate how long database stuff will take
            for dbHit in page.get('databases',[]):
                dbCost=self._info.get('databases',{}).get(dbHit.get('type'))
                for crud in dbHit.get('crud',[]):
                    sub=dbCost.get(crud)
                    if sub is None:
                        sub=4
                        t=dbHit.get('type')
                        warning=f'Unknown db access estimate for {t} [{crud}]'
                        print(warning)
                    line=' '.join((
                        crud,
                        dbHit.get('type'),
                        dbHit.get('name')
                        ))
                    bill.add(line,sub)
        return bill


if __name__=='__main__':
    import sys
    est=Estimator()
    bill=est.estimateFile(sys.argv[1])
    print(bill)
